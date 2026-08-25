/*
 * ============================================================
 *  SMART COOKER — Firmware v3.4  (time-proportional thermostat)
 *  Arduino Uno  |  240 V / 9 A circuit  |  SSR output
 *
 *  CHANGES FROM v3.3
 *  ───────────────────────────────────
 *   - Load cell removed. All HX711 / weight code is gone: no scale
 *     object, no baseline/tare, no WEIGHT output, and the TARE and
 *     CALIB_RAW commands no longer exist. Temperature, relay control,
 *     modes and safety are unchanged.
 *
 *  HOW THE THERMOSTAT WORKS
 *  ───────────────────────────────────
 *  Time is divided into windows of TPC_WINDOW_MS (2 s). Each window
 *  the firmware computes how hard to drive the element (the "duty"):
 *
 *    error = target - currentTemp
 *      error >= PROP_BAND_C  -> duty 100%  (far below: full power)
 *      error <= 0            -> duty 0%    (at/above target: off)
 *      in between            -> duty = error / PROP_BAND_C
 *
 *  So with PROP_BAND_C = 10 and target = 60:
 *      50 C and below -> 100% on
 *      55 C           -> 50%  on  (half the window on, half off)
 *      58 C           -> 20%  on
 *      60 C and above -> 0%   on  (idling, just trickling heat in)
 *
 *  This is what holds temperature: near the target the element is off
 *  for most of each window and on for a little.
 *
 *  SAFETY (always enforced)
 *     - High-temp cutout  -> relay off above OVERTEMP_C, resumes below
 *                            OVERTEMP_RECOVER_C (non-latching)
 *     - Sensor fault/NaN  -> relay off while faulted, resumes on good
 *                            reads (after 2 consecutive bad reads)
 *     - EMERGENCY_STOP    -> latched off until FAULT_RESET
 *
 *  HARDWARE WIRING
 *    Relay/SSR control "+"  -> pin 8     (HIGH = energised)
 *    Relay/SSR control "GND"-> Arduino GND
 *    MAX6675  -> SO=4, CS=5, SCK=6
 *    Mains LIVE -> relay in ; relay out -> element -> NEUTRAL
 *
 *  SERIAL COMMANDS (9600 baud)
 *    RELAY_MAIN_ON / RELAY_MAIN_OFF
 *    RELAY_HEATER_ON / RELAY_HEATER_OFF
 *    SET_MODE_LOW / SET_MODE_MEDIUM / SET_MODE_HIGH / SET_MODE_OFF
 *    GET_MODE
 *    SET_POWER_NN   (manual on/off in MODE_OFF: 0 = off, >0 = full on)
 *    EMERGENCY_STOP / FAULT_RESET / READ_SENSORS
 *
 *  SENSOR OUTPUT (every 2 s)
 *    TEMP:nn.nn  VOLT:240.0  CURR:9.00
 *    POW:nnnn.n  MODE:..  TARGET:nn.n  RELAY:ON|OFF  DUTY:nn
 * ============================================================
 */

#include <math.h>
#include "max6675.h"

// ── Pins ──────────────────────────────────────────────────────
#define SSR_PIN   8
#define TC_SO     4
#define TC_CS     5
#define TC_SCK    6

// ── Relay polarity ───────────────────────────────────────────
#define RELAY_ACTIVE_HIGH  true     // set false for active-low module boards

// ── Mode target temperatures (°C) — EDIT FOR YOUR RECIPES ────
#define SET_TEMP_LOW       60.0f
#define SET_TEMP_MEDIUM    90.0f
#define SET_TEMP_HIGH     110.0f

// ── Time-proportional control ────────────────────────────────
#define PROP_BAND_C        10.0f    // throttle band below target (°C)
#define TPC_WINDOW_MS      2000     // length of each on/off window (ms)

// ── Electrical nameplate (no V/I sensors) ────────────────────
#define RATED_VOLTAGE_V    240.0f
#define RATED_CURRENT_A      9.0f

// ── Hard safety limits (non-latching high-limit) ─────────────
#define OVERTEMP_C         200.0f   // element forced off above this
#define OVERTEMP_RECOVER_C 180.0f   // normal control resumes below this
#define SENSOR_FAULT_C      -5.0f
#define MAX_BAD_TC_READS       2    // consecutive bad reads before cutout

// ── Timing ───────────────────────────────────────────────────
#define SENSOR_INTERVAL_MS  2000
#define TC_MIN_READ_MS       250

// ── Modes ────────────────────────────────────────────────────
#define MODE_OFF     0
#define MODE_LOW     1
#define MODE_MEDIUM  2
#define MODE_HIGH    3

// ── Objects ──────────────────────────────────────────────────
MAX6675 thermocouple(TC_SCK, TC_CS, TC_SO);

// ── State ────────────────────────────────────────────────────
bool  mainRelayArmed = false;
bool  heaterEnabled  = false;
bool  relayOn        = false;
bool  faultTripped   = false;   // set only by manual EMERGENCY_STOP (latches)
bool  overtempCutout = false;   // non-latching high-limit state
int   currentMode    = MODE_OFF;
bool  manualOn       = false;   // SET_POWER_NN in MODE_OFF

float lastTemperature = 0.0f;
int   badTcReads      = 0;

// Time-proportional state
unsigned long windowStart = 0;
float currentDuty = 0.0f;       // 0.0 .. 1.0, fraction of window element is ON

unsigned long lastSensorTime = 0;
unsigned long lastTCReadTime = 0;
String serialBuffer = "";

// ── Helpers ──────────────────────────────────────────────────
const char* modeName() {
  switch (currentMode) {
    case MODE_LOW:    return "LOW";
    case MODE_MEDIUM: return "MEDIUM";
    case MODE_HIGH:   return "HIGH";
    default:          return "OFF";
  }
}

float targetTemp() {
  switch (currentMode) {
    case MODE_LOW:    return SET_TEMP_LOW;
    case MODE_MEDIUM: return SET_TEMP_MEDIUM;
    case MODE_HIGH:   return SET_TEMP_HIGH;
    default:          return 0.0f;
  }
}

void setRelay(bool on) {
  bool allowed = on && mainRelayArmed && heaterEnabled && !faultTripped;
  relayOn = allowed;
  digitalWrite(SSR_PIN,
    RELAY_ACTIVE_HIGH ? (allowed ? HIGH : LOW) : (allowed ? LOW : HIGH));
}

void readThermocouple() {
  float t = thermocouple.readCelsius();
  if (isnan(t) || t < SENSOR_FAULT_C) {
    badTcReads++;
  } else {
    badTcReads = 0;
    lastTemperature = t;
  }
}

// ── Setup ────────────────────────────────────────────────────
void setup() {
  Serial.begin(9600);
  pinMode(SSR_PIN, OUTPUT);
  setRelay(false);

  delay(500);

  Serial.println("ACK:BOOT_OK");
  Serial.println("INFO:FIRMWARE_V3.4_TIMEPROP");
  Serial.println("INFO:LOW_60C_MEDIUM_90C_HIGH_110C");
  Serial.println("INFO:STEP1_RELAY_MAIN_ON");
  Serial.println("INFO:STEP2_RELAY_HEATER_ON");
  Serial.println("INFO:STEP3_SET_MODE_LOW_MEDIUM_OR_HIGH");
}

// ── Main loop ────────────────────────────────────────────────
void loop() {
  readIncomingSerial();
  unsigned long now = millis();

  if (now - lastSensorTime >= SENSOR_INTERVAL_MS) {
    lastSensorTime = now;
    readSensors();
    checkSafetyLimits();
    sendSensorData();
  } else if (now - lastTCReadTime >= TC_MIN_READ_MS) {
    lastTCReadTime = now;
    readThermocouple();
    checkSafetyLimits();
  }

  updateHeater();
}

// ── Time-proportional heater control ─────────────────────────
void updateHeater() {
  // Hold OFF for any active protection or if not armed.
  if (faultTripped || !mainRelayArmed || !heaterEnabled
      || overtempCutout || badTcReads >= MAX_BAD_TC_READS) {
    setRelay(false);
    currentDuty = 0.0f;
    return;
  }

  if (currentMode == MODE_OFF) {
    // Manual mode: relay simply follows SET_POWER_NN (on/off)
    setRelay(manualOn);
    currentDuty = manualOn ? 1.0f : 0.0f;
    return;
  }

  float target = targetTemp();
  unsigned long now = millis();

  // At the start of each window, recompute how hard to drive the element.
  if (now - windowStart >= TPC_WINDOW_MS) {
    windowStart = now;
    float error = target - lastTemperature;
    if (error >= PROP_BAND_C)      currentDuty = 1.0f;            // far below -> full power
    else if (error <= 0.0f)        currentDuty = 0.0f;            // at/above target -> off
    else                           currentDuty = error / PROP_BAND_C;  // throttle
  }

  // Within the window, ON for the first (duty * window) ms, OFF for the rest.
  unsigned long onTime = (unsigned long)(currentDuty * TPC_WINDOW_MS);
  bool shouldBeOn = (now - windowStart) < onTime;
  setRelay(shouldBeOn);
}

// ── Serial input ─────────────────────────────────────────────
void readIncomingSerial() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (serialBuffer.length() > 0) {
        handleCommand(serialBuffer);
        serialBuffer = "";
      }
    } else {
      serialBuffer += c;
    }
  }
}

// ── Command handler ──────────────────────────────────────────
void handleCommand(const String& cmd) {
  if (cmd == "RELAY_MAIN_ON") {
    if (faultTripped) { Serial.println("FAULT:LOCKED"); return; }
    mainRelayArmed = true;
    Serial.println("ACK:RELAY_MAIN_ON");

  } else if (cmd == "RELAY_MAIN_OFF") {
    mainRelayArmed = false; heaterEnabled = false; manualOn = false;
    setRelay(false);
    Serial.println("ACK:RELAY_MAIN_OFF");

  } else if (cmd == "RELAY_HEATER_ON") {
    if (faultTripped)    { Serial.println("FAULT:LOCKED"); return; }
    if (!mainRelayArmed) { Serial.println("INFO:MAIN_NOT_ARMED"); return; }
    heaterEnabled = true;
    windowStart = millis();        // start a fresh control window
    Serial.println("ACK:RELAY_HEATER_ON");

  } else if (cmd == "RELAY_HEATER_OFF") {
    heaterEnabled = false; manualOn = false;
    setRelay(false);
    Serial.println("ACK:RELAY_HEATER_OFF");

  } else if (cmd == "SET_MODE_LOW") {
    if (faultTripped) { Serial.println("FAULT:LOCKED"); return; }
    currentMode = MODE_LOW; windowStart = millis();
    Serial.println("ACK:SET_MODE_LOW");
    Serial.println("INFO:TARGET_60C");

  } else if (cmd == "SET_MODE_MEDIUM") {
    if (faultTripped) { Serial.println("FAULT:LOCKED"); return; }
    currentMode = MODE_MEDIUM; windowStart = millis();
    Serial.println("ACK:SET_MODE_MEDIUM");
    Serial.println("INFO:TARGET_90C");

  } else if (cmd == "SET_MODE_HIGH") {
    if (faultTripped) { Serial.println("FAULT:LOCKED"); return; }
    currentMode = MODE_HIGH; windowStart = millis();
    Serial.println("ACK:SET_MODE_HIGH");
    Serial.println("INFO:TARGET_110C");

  } else if (cmd == "SET_MODE_OFF") {
    currentMode = MODE_OFF; manualOn = false;
    setRelay(false);
    Serial.println("ACK:SET_MODE_OFF");

  } else if (cmd == "GET_MODE") {
    Serial.print("MODE:"); Serial.println(modeName());

  } else if (cmd.startsWith("SET_POWER_")) {
    if (faultTripped) { Serial.println("FAULT:LOCKED"); return; }
    if (currentMode != MODE_OFF) {
      Serial.println("INFO:POWER_LOCKED_BY_MODE_SEND_SET_MODE_OFF_FIRST");
      return;
    }
    int val = cmd.substring(10).toInt();
    manualOn = (val > 0);
    Serial.print("ACK:SET_POWER_"); Serial.println(val);

  } else if (cmd == "EMERGENCY_STOP") {
    emergencyStop("EMERGENCY_STOP_CMD");
    Serial.println("ACK:EMERGENCY_STOP");

  } else if (cmd == "FAULT_RESET") {
    faultTripped = false; mainRelayArmed = false; heaterEnabled = false;
    manualOn = false; currentMode = MODE_OFF; badTcReads = 0;
    currentDuty = 0.0f; overtempCutout = false;
    setRelay(false);
    Serial.println("ACK:FAULT_RESET");
    Serial.println("INFO:STEP1_RELAY_MAIN_ON");

  } else if (cmd == "READ_SENSORS") {
    readSensors(); sendSensorData();
    Serial.println("ACK:READ_SENSORS");

  } else {
    Serial.print("ACK:UNKNOWN:"); Serial.println(cmd);
  }
}

// ── Sensors ──────────────────────────────────────────────────
void readSensors() {
  unsigned long now = millis();
  if (now - lastTCReadTime >= TC_MIN_READ_MS) {
    lastTCReadTime = now;
    readThermocouple();
  }
}

void sendSensorData() {
  float power = relayOn ? (RATED_VOLTAGE_V * RATED_CURRENT_A) : 0.0f;
  Serial.print("TEMP:");   Serial.println(lastTemperature, 2);
  Serial.print("VOLT:");   Serial.println(RATED_VOLTAGE_V, 1);
  Serial.print("CURR:");   Serial.println(RATED_CURRENT_A, 2);
  Serial.print("POW:");    Serial.println(power,           1);
  Serial.print("MODE:");   Serial.println(modeName());
  Serial.print("TARGET:"); Serial.println(targetTemp(),    1);
  Serial.print("RELAY:");  Serial.println(relayOn ? "ON" : "OFF");
  Serial.print("DUTY:");   Serial.println((int)(currentDuty * 100));
}

// ── Safety ───────────────────────────────────────────────────
void checkSafetyLimits() {
  // Sensor fault: cannot heat blind. Cut while faulted; updateHeater()
  // keeps the element off until good reads clear badTcReads. Non-latching.
  if (badTcReads >= MAX_BAD_TC_READS) {
    setRelay(false);
    return;
  }

  // Non-latching high-limit with hysteresis:
  //   - above OVERTEMP_C        -> hold element OFF
  //   - back below RECOVER_C    -> allow normal control to resume
  if (lastTemperature >= OVERTEMP_C)              overtempCutout = true;
  else if (lastTemperature <= OVERTEMP_RECOVER_C) overtempCutout = false;
}

void emergencyStop(const String& reason) {
  mainRelayArmed = false; heaterEnabled = false; manualOn = false;
  faultTripped = true; currentMode = MODE_OFF; currentDuty = 0.0f;
  setRelay(false);
  digitalWrite(SSR_PIN, RELAY_ACTIVE_HIGH ? LOW : HIGH);
  Serial.print("FAULT:"); Serial.println(reason);
}
