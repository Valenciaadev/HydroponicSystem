// Candidato Nano clasico ATmega328P. NO subir antes de confirmar HardwareConfig.
#include <Arduino.h>
#include <EEPROM.h>
#include <math.h>
#include "HardwareConfig.h"
#include "NanoRuntime.h"
#include "BootCounter.h"
#if !defined(__AVR_ATmega328P__)
#error "Este candidato requiere Nano clasico ATmega328P; confirmar el chip real."
#endif

// El orden interno corresponde a las keys canonicas, no a los canales del rele.
static const int8_t PINES_SALIDA[6]={PIN_VENTILADOR,PIN_BOMBA_FLORA_BLOOM,
  PIN_BOMBA_FLORA_GROW,PIN_BOMBA_FLORA_MICRO,PIN_LAMPARA_LED,PIN_BOMBA_AGUA};
static const int8_t NIVELES_ACTIVOS[6]={NIVEL_ACTIVO_VENTILADOR,NIVEL_ACTIVO_BOMBA_FLORA_BLOOM,
  NIVEL_ACTIVO_BOMBA_FLORA_GROW,NIVEL_ACTIVO_BOMBA_FLORA_MICRO,NIVEL_ACTIVO_LAMPARA_LED,NIVEL_ACTIVO_BOMBA_AGUA};
static const uint32_t MAXIMOS_MS[6]={MAX_ENCENDIDO_VENTILADOR_MS,MAX_ENCENDIDO_BOMBA_FLORA_BLOOM_MS,
  MAX_ENCENDIDO_BOMBA_FLORA_GROW_MS,MAX_ENCENDIDO_BOMBA_FLORA_MICRO_MS,MAX_ENCENDIDO_LAMPARA_LED_MS,MAX_ENCENDIDO_BOMBA_AGUA_MS};

class NanoHardware: public hbnano::Hardware {
  bool configured=false;
 public:
  bool prepare() {
    if(!CABLEADO_Y_NIVELES_CONFIRMADOS) return false;
    const int8_t sensorPins[6]={PIN_SENSOR_PH_ANALOGICO,PIN_SENSOR_ORP_ANALOGICO,
      PIN_SENSOR_TEMPERATURA_AGUA,PIN_SENSOR_TEMPERATURA_HUMEDAD_AIRE,PIN_SENSOR_NIVEL_TRIG,PIN_SENSOR_NIVEL_ECHO};
    for(uint8_t i=0;i<6;++i) {
      if(PINES_SALIDA[i]<2||PINES_SALIDA[i]>19||NIVELES_ACTIVOS[i]<0||NIVELES_ACTIVOS[i]>1||!MAXIMOS_MS[i]||MAXIMOS_MS[i]>86400000UL) return false;
      for(uint8_t j=0;j<i;++j) if(PINES_SALIDA[i]==PINES_SALIDA[j]) return false;
      for(uint8_t j=0;j<6;++j) if(sensorPins[j]>=0&&PINES_SALIDA[i]==sensorPins[j]) return false;
    }
    for(uint8_t i=0;i<6;++i) if(sensorPins[i]>=0) {
      if(sensorPins[i]<2||sensorPins[i]>21) return false;
      for(uint8_t j=0;j<i;++j) if(sensorPins[i]==sensorPins[j]) return false;
    }
    if((PH_ANALOGICO_CONFIRMADO_Y_CALIBRADO&&(PIN_SENSOR_PH_ANALOGICO<14||PIN_SENSOR_PH_ANALOGICO>21||PH_PENDIENTE_POR_CUENTA_ADC==0))||
       (ORP_ANALOGICO_CONFIRMADO_Y_CALIBRADO&&(PIN_SENSOR_ORP_ANALOGICO<14||PIN_SENSOR_ORP_ANALOGICO>21||ORP_MV_POR_CUENTA_ADC==0))) return false;
    // Preload OFF latch before making any verified relay pin an OUTPUT.
    for(uint8_t i=0;i<6;++i) { digitalWrite(PINES_SALIDA[i],!NIVELES_ACTIVOS[i]); pinMode(PINES_SALIDA[i],OUTPUT); }
    configured=true; return true;
  }
  bool apply(uint8_t i,bool on) override {
    if(!configured||i>=6) return false;
    uint8_t level=on?NIVELES_ACTIVOS[i]:!NIVELES_ACTIVOS[i];
    digitalWrite(PINES_SALIDA[i],level);
    // Output pin readback only: this does NOT prove flow, light or motor motion.
    return digitalRead(PINES_SALIDA[i])==level;
  }
  hbnano::Sample sample(uint8_t i) override {
    const hbnano::Sample missing={false,false,0}, error={false,true,0};
    if(i!=2&&i!=3) return missing; // Modelo de esos cuatro canales pendiente.
    bool ph=i==3;
    if(!(ph?PH_ANALOGICO_CONFIRMADO_Y_CALIBRADO:ORP_ANALOGICO_CONFIRMADO_Y_CALIBRADO)) return missing;
    int8_t pin=ph?PIN_SENSOR_PH_ANALOGICO:PIN_SENSOR_ORP_ANALOGICO;
    if(!configured||pin<14||pin>21) return error;
    int count=analogRead(pin);
    float value=count*(ph?PH_PENDIENTE_POR_CUENTA_ADC:ORP_MV_POR_CUENTA_ADC)+(ph?PH_OFFSET:ORP_OFFSET_MV);
    if(!isfinite(value)||value<=-2147483.0f||value>=2147483.0f) return error;
    hbnano::Sample result={true,false,int32_t(value*1000.0f)}; return result;
  }
};

static char BOOT_ID[17]={0};
static NanoHardware hardware;
static const hbnano::Config configuration={BOOT_ID,MAXIMOS_MS,PERIODO_TELEMETRIA_MS};
static hbnano::Runtime controller(configuration,hardware);

void setup() {
  // No pin guesses and no successful handshake with incomplete configuration.
  if(hardware.prepare()) (void)hbnano::nextBoot(EEPROM,IDENTIFICADOR_PLACA_PARA_BOOTS,BOOT_ID);
  (void)controller.begin();
  Serial.begin(VELOCIDAD_SERIAL);
}

void loop() {
  // Safety is polled even while serial TX drains; no delay()/pulseIn()/String.
  controller.poll(millis());
  if(!controller.inputReady()&&Serial.available()>0) controller.byte(char(Serial.read()));
  uint8_t count=0;
  while(controller.outputReady()&&Serial.availableForWrite()>0&&count++<16) Serial.write(controller.output());
}
