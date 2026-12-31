// AirNode-S3 rev 1.1 firmware: ESP32-S3 + SCD41 (CO2, T, RH) + SGP41 (VOC, NOx) + 2.13" e-paper
// License: MIT
#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <math.h>
#include <VOCGasIndexAlgorithm.h>
#include <NOxGasIndexAlgorithm.h>
#include <GxEPD2_BW.h>
#include <Fonts/FreeSansBold18pt7b.h>

// Pin map, same as hardware/AirNode-S3.kicad_sch rev 1.1
static constexpr int PIN_SDA = 8, PIN_SCL = 9, PIN_BUZZ = 14, PIN_LED = 1;
static constexpr int EP_DIN = 38, EP_CLK = 39, EP_CS = 40, EP_DC = 41, EP_RST = 42, EP_BUSY = 2;
static constexpr uint8_t ADDR_SCD41 = 0x62, ADDR_SGP41 = 0x59;

GxEPD2_BW<GxEPD2_213_BN, GxEPD2_213_BN::HEIGHT> epd(GxEPD2_213_BN(EP_CS, EP_DC, EP_RST, EP_BUSY));
static VOCGasIndexAlgorithm vocAlgo;
static NOxGasIndexAlgorithm noxAlgo;

enum AirClass : uint8_t { CLASS_CLEAN = 0, CLASS_VENTILATE = 1, CLASS_FLUX_FUME = 2, CLASS_STALE_CO2 = 3 };
static const char* CLASS_NAMES[4] = {"CLEAN", "VENTILATE", "FLUX_FUME", "STALE_CO2"};

// Small fixed-weight network (6 inputs -> 8 hidden ReLU -> 4 logits).
// The weights were set by hand from expected sensor behaviour. They are not trained on recorded data.
// Inputs (normalized): [co2_norm, dco2_dt, voc_norm, dvoc_dt, nox_norm, temp_dev]
struct TinyAirMLP {
    static constexpr int IN_DIM = 6;
    static constexpr int HID = 8;
    static constexpr int OUT_DIM = 4;

    static AirClass classify(const float x[IN_DIM], float probs[OUT_DIM]) {
        // see note above
        static const float W1[HID][IN_DIM] = {
            {-1.8f, -0.4f, -1.9f, -0.8f, -1.2f, -0.2f}, // Clean detector
            { 1.2f,  0.5f,  0.6f,  0.2f,  0.3f,  0.1f}, // Mild CO2 rise
            { 0.2f,  0.1f,  2.1f,  2.6f,  1.4f,  0.2f}, // Rapid solder-flux VOC spike
            { 2.4f,  0.9f,  0.3f, -0.2f,  0.1f,  0.3f}, // High stale CO2
            {-0.5f,  0.0f,  1.8f,  1.5f,  1.8f,  0.0f}, // NOx/VOC solvent plume
            { 1.6f, -0.3f, -0.4f, -0.5f, -0.2f,  0.4f}, // Sustained room occupancy
            {-1.1f, -0.2f, -1.2f, -0.5f, -0.8f,  0.0f}, // Baseline anchor
            { 0.4f,  0.3f,  1.1f,  1.9f,  0.6f,  0.2f}  // Transient spike guard
        };
        static const float BIAS1[HID] = {1.4f, -0.6f, -1.2f, -1.4f, -1.1f, -0.7f, 1.0f, -0.9f};
        static const float W2[OUT_DIM][HID] = {
            { 1.8f, -0.9f, -1.6f, -1.7f, -1.4f, -0.8f,  1.3f, -1.1f}, // CLEAN
            {-0.8f,  1.5f, -0.3f,  0.4f,  0.2f,  0.9f, -0.5f,  0.3f}, // VENTILATE
            {-1.5f, -0.2f,  2.2f, -0.4f,  1.6f, -0.5f, -1.0f,  1.7f}, // FLUX_FUME
            {-1.4f,  0.8f, -0.5f,  2.3f, -0.2f,  1.4f, -0.9f, -0.3f}  // STALE_CO2
        };
        static const float BIAS2[OUT_DIM] = {0.2f, -0.1f, -0.3f, -0.3f};

        float h[HID];
        for (int i = 0; i < HID; ++i) {
            float s = BIAS1[i];
            for (int j = 0; j < IN_DIM; ++j) s += W1[i][j] * x[j];
            h[i] = s > 0.0f ? s : 0.0f;
        }
        float logits[OUT_DIM];
        float max_l = -1e9f;
        for (int k = 0; k < OUT_DIM; ++k) {
            float s = BIAS2[k];
            for (int i = 0; i < HID; ++i) s += W2[k][i] * h[i];
            logits[k] = s;
            if (s > max_l) max_l = s;
        }
        float sum_e = 0.0f;
        int best = 0;
        for (int k = 0; k < OUT_DIM; ++k) {
            probs[k] = expf(logits[k] - max_l);
            sum_e += probs[k];
            if (logits[k] > logits[best]) best = k;
        }
        for (int k = 0; k < OUT_DIM; ++k) probs[k] /= sum_e;
        return static_cast<AirClass>(best);
    }
};

// ---------- Sensirion I2C helpers (16-bit commands, CRC-8 poly 0x31) ----------
static uint8_t crc8(const uint8_t* d) {
    uint8_t c = 0xFF;
    for (int i = 0; i < 2; ++i) { c ^= d[i]; for (int b = 0; b < 8; ++b) c = (c & 0x80) ? (c << 1) ^ 0x31 : c << 1; }
    return c;
}
static bool sendCmd(uint8_t addr, uint16_t cmd, const uint16_t* args = nullptr, int n = 0) {
    Wire.beginTransmission(addr); Wire.write(cmd >> 8); Wire.write(cmd & 0xFF);
    for (int i = 0; i < n; ++i) {
        uint8_t w[2] = {(uint8_t)(args[i] >> 8), (uint8_t)(args[i] & 0xFF)};
        Wire.write(w, 2); Wire.write(crc8(w));
    }
    return Wire.endTransmission() == 0;
}
static bool readWords(uint8_t addr, uint16_t* out, int n) {
    if (Wire.requestFrom(addr, (uint8_t)(3 * n)) != 3 * n) return false;
    bool ok = true;
    for (int i = 0; i < n; ++i) {
        uint8_t w[2]; w[0] = Wire.read(); w[1] = Wire.read();
        ok &= crc8(w) == (uint8_t)Wire.read(); out[i] = (w[0] << 8) | w[1];
    }
    return ok;
}

static bool  scdOk = false, sgpOk = false, haveCo2 = false;
static float co2 = 0, tempC = 25, rh = 50;
static int32_t vocIdx = 0, noxIdx = 0;
static uint32_t tBoot = 0;

static void pollScd41() {
    uint16_t w[3];
    if (!sendCmd(ADDR_SCD41, 0xE4B8)) { scdOk = false; return; }
    delay(1);
    if (!readWords(ADDR_SCD41, w, 1)) { scdOk = false; return; }
    scdOk = true;
    if ((w[0] & 0x07FF) == 0) return;                      // no new sample yet
    if (!sendCmd(ADDR_SCD41, 0xEC05)) return;
    delay(1);
    if (!readWords(ADDR_SCD41, w, 3)) return;
    co2 = w[0]; tempC = -45.0f + 175.0f * w[1] / 65535.0f; rh = 100.0f * w[2] / 65535.0f; haveCo2 = true;
}
static void pollSgp41() {
    uint16_t comp[2] = {(uint16_t)(rh * 65535.0f / 100.0f), (uint16_t)((tempC + 45.0f) * 65535.0f / 175.0f)}, w[2];
    bool conditioning = millis() - tBoot < 10000;          // datasheet: 10 s at most
    sgpOk = sendCmd(ADDR_SGP41, conditioning ? 0x2612 : 0x2619, comp, 2);
    if (!sgpOk) return;
    delay(50);
    sgpOk = readWords(ADDR_SGP41, w, conditioning ? 1 : 2);
    if (!sgpOk) return;
    vocIdx = vocAlgo.process(w[0]);
    if (!conditioning) noxIdx = noxAlgo.process(w[1]);
}

static void draw(const char* state) {
    epd.setRotation(1); epd.setFullWindow(); epd.firstPage();
    do {
        epd.fillScreen(GxEPD_WHITE); epd.setTextColor(GxEPD_BLACK);
        epd.setFont(&FreeSansBold18pt7b); epd.setCursor(6, 36);
        if (haveCo2) epd.printf("%.0f ppm", co2); else epd.print("-- ppm");
        epd.setFont(nullptr); epd.setTextSize(2);
        epd.setCursor(6, 52);  epd.printf("%.1f C  %.0f %%RH", tempC, rh);
        epd.setCursor(6, 76);  epd.printf("VOC %ld  NOx %ld", (long)vocIdx, (long)noxIdx);
        epd.setCursor(6, 102); epd.print(state);
    } while (epd.nextPage());
    epd.hibernate();
}

void setup() {
    pinMode(PIN_BUZZ, OUTPUT); digitalWrite(PIN_BUZZ, LOW);
    pinMode(PIN_LED, OUTPUT);
    Serial.begin(115200);
    Wire.begin(PIN_SDA, PIN_SCL, 100000);
    SPI.begin(EP_CLK, -1, EP_DIN, EP_CS);
    epd.init(0);
    delay(30);
    sendCmd(ADDR_SCD41, 0x3F86); delay(500);               // stop, in case the MCU was reset on its own
    scdOk = sendCmd(ADDR_SCD41, 0x21B1);                   // periodic measurement, one sample every 5 s
    tBoot = millis();
    Serial.printf("{\"boot\":\"AirNode-S3\",\"rev\":\"1.1\",\"scd41\":%d}\n", scdOk);
}

void loop() {
    static uint32_t t1 = 0, t5 = 0, tDraw = 0;
    static float prevCo2 = NAN, prevVoc = NAN; static int shown = -1;
    uint32_t now = millis();
    if (now - t1 >= 1000) { t1 = now; pollSgp41(); }       // the index algorithm expects 1 Hz samples
    if (now - t5 < 5000) return;
    t5 = now;
    pollScd41();

    int cls = -1; float conf = 0;
    if (scdOk && sgpOk && haveCo2 && vocIdx > 0) {         // VOC index stays 0 while it is warming up
        float x[6] = {(co2 - 400.0f) / 1000.0f, isnan(prevCo2) ? 0 : (co2 - prevCo2) / 100.0f, (vocIdx - 100.0f) / 200.0f,
                      isnan(prevVoc) ? 0 : (vocIdx - prevVoc) / 50.0f, noxIdx / 100.0f, (tempC - 24.0f) / 10.0f};
        float probs[4];
        cls = TinyAirMLP::classify(x, probs); conf = probs[cls]; prevCo2 = co2; prevVoc = vocIdx;
    }
    digitalWrite(PIN_LED, cls == CLASS_FLUX_FUME || cls == CLASS_STALE_CO2);
    if (cls == CLASS_FLUX_FUME) { digitalWrite(PIN_BUZZ, HIGH); delay(120); digitalWrite(PIN_BUZZ, LOW); }
    const char* state = cls >= 0 ? CLASS_NAMES[cls] : (!scdOk || !sgpOk) ? "SENSOR ERROR" : "WARMING UP";
    Serial.printf("{\"ms\":%lu,\"co2_ppm\":%.0f,\"temp_c\":%.2f,\"rh_pct\":%.1f,\"voc_idx\":%ld,\"nox_idx\":%ld,\"state\":\"%s\",\"conf\":%.3f,\"scd41\":%d,\"sgp41\":%d}\n",
                  (unsigned long)now, co2, tempC, rh, (long)vocIdx, (long)noxIdx, state, conf, scdOk, sgpOk);
    if (tDraw == 0 || now - tDraw >= 180000 || (cls != shown && now - tDraw >= 30000)) { tDraw = now; shown = cls; draw(state); }
}
