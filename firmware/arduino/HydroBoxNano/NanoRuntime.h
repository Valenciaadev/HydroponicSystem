#pragma once
// Fixed-storage board implementation of HBX/1. No String, heap, STL or exceptions.
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <stdio.h>
#ifdef __AVR__
#include <avr/pgmspace.h>
#define HB_TEXT(s) PSTR(s)
#define hb_read(p) pgm_read_byte(p)
#define hb_cmp(a,b) strcmp_P(a,b)
#define hb_ncmp(a,b,n) strncmp_P(a,b,n)
#else
#define HB_TEXT(s) (s)
#define hb_read(p) (*(p))
#define hb_cmp(a,b) strcmp(a,b)
#define hb_ncmp(a,b,n) strncmp(a,b,n)
#endif

namespace hbnano {
enum { SensorCount=6, ActuatorCount=6, RecordCount=4, MaxFrame=512, TxSize=288 };
enum Operation { SetState, RunFor, AllOff };
enum Fault { NoFault, HardwareFault, Watchdog, Preempted, SafetyLimit };
struct Sample { bool present; bool error; int32_t milli; };
struct Config { const char* boot; const uint32_t* maxOn; uint32_t telemetryMs; };
struct Hardware {
  virtual bool apply(uint8_t actuator, bool on)=0;
  virtual Sample sample(uint8_t sensor)=0;
};
inline const char* sensor(uint8_t n) {
  switch(n) { case 0:return HB_TEXT("air_humidity"); case 1:return HB_TEXT("air_temperature");
    case 2:return HB_TEXT("orp"); case 3:return HB_TEXT("ph");
    case 4:return HB_TEXT("water_level"); default:return HB_TEXT("water_temperature"); }
}
inline const char* unit(uint8_t n) {
  switch(n) { case 0:return HB_TEXT("percent"); case 2:return HB_TEXT("mV");
    case 3:return HB_TEXT("pH"); case 4:return HB_TEXT("cm"); default:return HB_TEXT("degC"); }
}
inline const char* actuator(uint8_t n) {
  switch(n) { case 0:return HB_TEXT("fan"); case 1:return HB_TEXT("flora_bloom_pump");
    case 2:return HB_TEXT("flora_grow_pump"); case 3:return HB_TEXT("flora_micro_pump");
    case 4:return HB_TEXT("led_lamp"); default:return HB_TEXT("water_pump"); }
}
inline uint16_t crcStep(uint16_t crc, uint8_t c) {
  crc ^= uint16_t(c)<<8;
  for(uint8_t i=0;i<8;++i) crc=(crc&0x8000)?uint16_t((crc<<1)^0x1021):uint16_t(crc<<1);
  return crc;
}
inline bool number(const char* s, uint32_t& n) {
  if(!s || !*s) return false;
  n=0;
  for(;*s;++s) { if(*s<'0'||*s>'9'||n>(UINT32_MAX-uint8_t(*s-'0'))/10) return false; n=n*10+uint8_t(*s-'0'); }
  return true;
}
inline int8_t hexDigit(char c) {
  return c>='0'&&c<='9'?c-'0':c>='a'&&c<='f'?c-'a'+10:-1;
}
inline bool uuid(const char* s, uint8_t* out) {
  if(!s||strlen(s)!=36||s[14]<'1'||s[14]>'5'||!(s[19]=='8'||s[19]=='9'||s[19]=='a'||s[19]=='b')) return false;
  uint8_t n=0;
  for(uint8_t i=0;i<36;) {
    if(i==8||i==13||i==18||i==23) { if(s[i++]!='-') return false; continue; }
    int8_t a=hexDigit(s[i++]), b=hexDigit(s[i++]);
    if(a<0||b<0) return false;
    if(out) out[n]=uint8_t(a*16+b);
    ++n;
  }
  return true;
}
inline void uuidText(const uint8_t* value, char* text) {
  uint8_t p=0;
  for(uint8_t n=0;n<16;++n) {
    if(n==4||n==6||n==8||n==10) text[p++]='-';
    uint8_t high=value[n]>>4, low=value[n]&15;
    text[p++]=char(high<10?'0'+high:'a'+high-10); text[p++]=char(low<10?'0'+low:'a'+low-10);
  }
  text[p]=0;
}

class Runtime {
 public:
  Runtime(const Config& c, Hardware& h):cfg(c),hal(h) { memset(records,0,sizeof records); memset(onAt,0,sizeof onAt); }
  bool begin() {
    initialized=cfg.boot&&strlen(cfg.boot)==16&&cfg.telemetryMs>=1000&&cfg.telemetryMs<=3600000UL;
    for(uint8_t i=0;i<16&&initialized;++i) if(hexDigit(cfg.boot[i])<0) initialized=false;
    // HAL must reject an unverified board WITHOUT configuring a guessed pin.
    for(uint8_t i=0;i<6;++i) {
      if(!cfg.maxOn[i]||cfg.maxOn[i]>86400000UL) initialized=false;
      if(!hal.apply(i,false)) initialized=false;
    }
    return initialized;
  }
  bool inputReady() const { return ready; }
  void byte(char c) {
    if(ready) { overrun=true; return; }
    if(c=='\n') { if(dropping) { dropping=false; length=0; overrun=true; return; } rx[length]=0; ready=true; return; }
    if(dropping) return;
    if(length>=MaxFrame-1) { dropping=true; length=0; return; }
    rx[length++]=c;
  }
  bool outputReady() const { return txAt<txLength; }
  char output() { return tx[txAt++]; }
  bool active() const { return armed; }
  void poll(uint32_t now) {
    lastTick=now;
    safety(now);
    if(outputReady()) return;
    txLength=txAt=0;
    if(job!=Idle) { emit(now); return; }
    // Complete input has precedence over unsolicited telemetry.
    if(ready) { process(now); ready=false; length=0; return; }
    if(overrun) { overrun=false; refTrusted=false; errorIsCommand=false; fail(HB_TEXT("FRAME_TOO_LONG")); return; }
    for(uint8_t i=0;i<RecordCount;++i) if(records[i].pending) {
      selected=i; step=2; job=Record; replayingRecord=false; records[i].pending=false; return;
    }
    if(snapshotPending) { step=0; job=Snapshot; snapshotPending=false; return; }
    if(linkFault) { refTrusted=true; errorIsCommand=false; fail(faultText(linkFault)); errorIsLink=true; linkFault=NoFault; return; }
    if(armed&&uint32_t(now-lastTelemetry)>=cfg.telemetryMs) {
      lastTelemetry=now; ++batch; step=0; job=Telemetry;
    }
  }

 private:
  struct Command {
    uint8_t id[16], session[16];
    uint64_t digest;
    uint32_t expiry, duration, accepted, ended;
    uint8_t op, key, target, fault;
    bool used, running, terminal, pending, applied;
  };
  enum Job { Idle, Handshake, Activation, Beat, Record, Snapshot, Telemetry, Error };
  enum Field { Action, Actuator, Boot, CommandId, Duration, Edge, Expiry, Heartbeat,
    MaxBytes, Op, Role, Safety, StateValue, Target, Uptime, Versions, FieldCount };
  Config cfg;
  Hardware& hal;
  char rx[MaxFrame+1], tx[TxSize];
  Command records[RecordCount];
  uint8_t errorUuid[16]={0};
  uint32_t onAt[6];
  char session[37]={0};
  uint32_t sequence=0, ref=0, lastHeartbeat=0, lastTelemetry=0, batch=0;
  uint32_t lastTick=0;
  uint64_t requestDigest=0;
  uint16_t length=0, txLength=0, txAt=0, crc=0xffff;
  const char* errorCode=nullptr;
  uint8_t job=Idle, step=0, selected=0, states=0, linkFault=NoFault;
  bool ready=false, dropping=false, overrun=false, initialized=false, armed=false, snapshotPending=false;
  bool refTrusted=false, errorIsCommand=false;
  bool errorIsLink=false;
  bool outputOverflow=false;
  bool replayingRecord=false;
  static bool reached(uint32_t now,uint32_t due) { return uint32_t(now-due)<0x80000000UL; }
  const char* faultText(uint8_t f) const {
    switch(f) { case Watchdog:return HB_TEXT("WATCHDOG_TIMEOUT"); case Preempted:return HB_TEXT("PREEMPTED");
      case SafetyLimit:return HB_TEXT("SAFETY_LIMIT"); default:return HB_TEXT("HARDWARE_FAULT"); }
  }
  void raw(char c) { if(txLength<TxSize) tx[txLength++]=c; else outputOverflow=true; }
  void body(char c) { crc=crcStep(crc,uint8_t(c)); raw(c); }
  void text(const char* s) { for(;*s;++s) body(*s); }
  void flash(const char* s) { char c; while((c=hb_read(s++))) body(c); }
  void integer(uint32_t n) { char b[11]; char* p=b+10; *p=0; do { *--p=char('0'+n%10); n/=10; } while(n); text(p); }
  void start(const char* type) { crc=0xffff; flash(HB_TEXT("HBX|1|")); flash(type); flash(HB_TEXT("|seq=")); integer(sequence++); }
  void key(const char* name) { body('|'); flash(name); body('='); }
  void f(const char* k,const char* v) { key(k); flash(v); }
  void n(const char* k,uint32_t value) { key(k); integer(value); }
  void boot() { key(HB_TEXT("boot_id")); text(cfg.boot); }
  void edge() { key(HB_TEXT("edge_session")); text(session); }
  void id(const Command& c) { char b[37]; uuidText(c.id,b); key(HB_TEXT("command_uuid")); text(b); }
  void recordEdge(const Command& c) { char b[37]; uuidText(c.session,b); key(HB_TEXT("edge_session")); text(b); }
  void end() {
    raw('|'); raw('c'); raw('r'); raw('c'); raw('=');
    for(int8_t i=12;i>=0;i-=4) { uint8_t h=(crc>>i)&15; raw(char(h<10?'0'+h:'A'+h-10)); }
    raw('\n');
    if(outputOverflow) {
      (void)allSafe(lastTick,HardwareFault); initialized=armed=false;
      txLength=txAt=0; outputOverflow=false; job=Idle; linkFault=HardwareFault;
    }
  }
  void fail(const char* code) {
    errorCode=code; selected=errorIsCommand?254:255;
    job=refTrusted?Error:Idle;
  }
  bool allSafe(uint32_t now,uint8_t reason) {
    bool ok=true;
    for(uint8_t i=0;i<6;++i) {
      if(hal.apply(i,false)) states &= uint8_t(~(1U<<i)); else ok=false;
    }
    for(uint8_t i=0;i<RecordCount;++i) if(records[i].running) finish(i,now,ok?reason:uint8_t(HardwareFault));
    return ok;
  }
  void finish(uint8_t i,uint32_t now,uint8_t fault) {
    Command& c=records[i]; c.running=false; c.terminal=true; c.ended=now; c.fault=fault; c.pending=true;
  }
  void safety(uint32_t now) {
    if(armed&&uint32_t(now-lastHeartbeat)>=5000) {
      if(!allSafe(now,Watchdog)) initialized=false;
      armed=false; snapshotPending=initialized; linkFault=Watchdog;
    }
    for(uint8_t i=0;i<RecordCount;++i) {
      Command& c=records[i];
      if(c.running&&uint32_t(now-c.accepted)>=c.duration) {
        bool ok=hal.apply(c.key,false); if(ok) states &= uint8_t(~(1U<<c.key));
        finish(i,now,ok?NoFault:HardwareFault); if(!ok) initialized=armed=false;
      }
    }
    for(uint8_t i=0;i<6;++i) if((states&(1U<<i))&&uint32_t(now-onAt[i])>=cfg.maxOn[i]) {
      bool ok=hal.apply(i,false); if(ok) states &= uint8_t(~(1U<<i));
      for(uint8_t j=0;j<RecordCount;++j) if(records[j].running&&records[j].key==i) finish(j,now,ok?SafetyLimit:HardwareFault);
      snapshotPending=ok; linkFault=ok?SafetyLimit:HardwareFault; if(!ok) initialized=armed=false;
    }
  }
  static int8_t field(const char* s) {
    if(!hb_cmp(s,HB_TEXT("action"))) return Action;
    if(!hb_cmp(s,HB_TEXT("actuator_key"))) return Actuator;
    if(!hb_cmp(s,HB_TEXT("boot_id"))) return Boot;
    if(!hb_cmp(s,HB_TEXT("command_uuid"))) return CommandId;
    if(!hb_cmp(s,HB_TEXT("duration_ms"))) return Duration;
    if(!hb_cmp(s,HB_TEXT("edge_session"))) return Edge;
    if(!hb_cmp(s,HB_TEXT("expires_uptime_ms"))) return Expiry;
    if(!hb_cmp(s,HB_TEXT("heartbeat_ms"))) return Heartbeat;
    if(!hb_cmp(s,HB_TEXT("max_frame"))) return MaxBytes;
    if(!hb_cmp(s,HB_TEXT("operation"))) return Op;
    if(!hb_cmp(s,HB_TEXT("role"))) return Role;
    if(!hb_cmp(s,HB_TEXT("safety"))) return Safety;
    if(!hb_cmp(s,HB_TEXT("state"))) return StateValue;
    if(!hb_cmp(s,HB_TEXT("target"))) return Target;
    if(!hb_cmp(s,HB_TEXT("uptime_ms"))) return Uptime;
    if(!hb_cmp(s,HB_TEXT("versions"))) return Versions;
    return -1;
  }
  bool decode(char** values,char*& type,uint16_t& mask) {
    if(length&&rx[length-1]=='\r') rx[--length]=0;
    if(length<20||length+1>MaxFrame) { fail(HB_TEXT("BAD_SYNTAX")); return false; }
    uint16_t sum=0xffff;
    uint16_t endAt=length-9;
    if(hb_ncmp(rx+endAt,HB_TEXT("|crc="),5)) { fail(HB_TEXT("BAD_SYNTAX")); return false; }
    uint16_t expected=0;
    for(uint8_t i=0;i<4;++i) {
      char c=rx[endAt+5+i];
      int8_t h=c>='A'&&c<='F'?c-'A'+10:c>='0'&&c<='9'?c-'0':-1;
      if(h<0) { fail(HB_TEXT("BAD_SYNTAX")); return false; } expected=uint16_t((expected<<4)|h);
    }
    for(uint16_t i=0;i<endAt;++i) { if(rx[i]<32||rx[i]>126) { fail(HB_TEXT("NON_ASCII")); return false; } sum=crcStep(sum,uint8_t(rx[i])); }
    if(sum!=expected) { fail(HB_TEXT("BAD_CRC")); return false; }
    if(hb_ncmp(rx,HB_TEXT("HBX|1|"),6)) { fail(HB_TEXT("UNSUPPORTED_VERSION")); return false; }
    rx[endAt]=0; type=rx+6; char* fields=strchr(type,'|');
    if(!fields) { fail(HB_TEXT("MISSING_FIELD")); return false; } *fields++=0;
    if(hb_ncmp(fields,HB_TEXT("seq="),4)) { fail(HB_TEXT("NON_CANONICAL")); return false; }
    char* after=strchr(fields,'|'); if(after) *after++=0;
    if(!number(fields+4,ref)) { fail(HB_TEXT("INVALID_VALUE")); return false; }
    refTrusted=true;
    // Digest original canonical payload INCLUDING optional extensions, but not
    // transmission seq. Typed fields are compared independently as well.
    requestDigest=14695981039346656037ULL;
    if(after) for(const char* p=after;*p;++p) { requestDigest^=uint8_t(*p); requestDigest*=1099511628211ULL; }
    if(after&&!*after) { fail(HB_TEXT("BAD_SYNTAX")); return false; }
    char* previous=nullptr; mask=0;
    while(after&&*after) {
      char* name=after; after=strchr(name,'|'); if(after) { *after++=0; if(!*after) { fail(HB_TEXT("BAD_SYNTAX")); return false; } }
      char* value=strchr(name,'='); if(!value) { fail(HB_TEXT("BAD_SYNTAX")); return false; } *value++=0;
      if(!*name||strlen(name)>32||*name<'a'||*name>'z'||!*value||strlen(value)>160) { fail(HB_TEXT("INVALID_VALUE")); return false; }
      for(char* p=name;*p;++p) if(!((*p>='a'&&*p<='z')||(*p>='0'&&*p<='9')||*p=='_')) { fail(HB_TEXT("BAD_SYNTAX")); return false; }
      if(previous&&strcmp(previous,name)>=0) { fail(HB_TEXT("NON_CANONICAL")); return false; } previous=name;
      for(char* p=value;*p;++p) if(!((*p>='a'&&*p<='z')||(*p>='A'&&*p<='Z')||(*p>='0'&&*p<='9')||*p=='.'||*p=='_'||*p==','||*p==':'||*p=='+'||*p=='/'||*p=='@'||*p=='-')) { fail(HB_TEXT("INVALID_VALUE")); return false; }
      int8_t index=field(name);
      if(index<0) { if(name[0]=='x'&&name[1]=='_') continue; fail(HB_TEXT("UNEXPECTED_FIELD")); return false; }
      mask |= uint16_t(1U)<<index; values[index]=value;
    }
    return true;
  }
  bool schema(uint16_t actual,uint16_t required) {
    if((actual&required)!=required) { fail(HB_TEXT("MISSING_FIELD")); return false; }
    if(actual!=required) { fail(HB_TEXT("UNEXPECTED_FIELD")); return false; } return true;
  }
  bool sessionMatches(char** v) const { return armed&&v[Boot]&&v[Edge]&&!strcmp(v[Boot],cfg.boot)&&!strcmp(v[Edge],session); }
  void process(uint32_t now) {
    refTrusted=false; errorIsCommand=false; errorIsLink=false;
    char* v[FieldCount]={nullptr}; char* type=nullptr; uint16_t mask=0;
    if(!decode(v,type,mask)) return;
    if((!hb_cmp(type,HB_TEXT("COMMAND"))||!hb_cmp(type,HB_TEXT("QUERY")))&&v[CommandId]) errorIsCommand=uuid(v[CommandId],errorUuid);
    if(!hb_cmp(type,HB_TEXT("HELLO"))) {
      uint32_t beat=0, bytes=0;
      if(!schema(mask,(1U<<Edge)|(1U<<Heartbeat)|(1U<<MaxBytes)|(1U<<Versions))) return;
      if(!uuid(v[Edge],nullptr)||strcmp(v[Versions],"1")||!number(v[Heartbeat],beat)||beat<250||beat>1666||!number(v[MaxBytes],bytes)||bytes<128||bytes>512) { fail(HB_TEXT("INVALID_VALUE")); return; }
      if(!allSafe(now,Preempted)) initialized=false;
      armed=false;
      if(!initialized) { fail(HB_TEXT("HARDWARE_FAULT")); errorIsLink=true; return; }
      memcpy(session,v[Edge],37); step=0; job=Handshake; return;
    }
    if(!hb_cmp(type,HB_TEXT("SESSION"))) {
      if(!schema(mask,(1U<<Action)|(1U<<Boot)|(1U<<Edge))) return;
      if(hb_cmp(v[Action],HB_TEXT("activate"))) { fail(HB_TEXT("INVALID_VALUE")); return; }
      if(!initialized||!session[0]||strcmp(v[Boot],cfg.boot)||strcmp(v[Edge],session)) { fail(HB_TEXT("SESSION_MISMATCH")); return; }
      if(!allSafe(now,Preempted)) { initialized=false; fail(HB_TEXT("HARDWARE_FAULT")); return; }
      armed=true; lastHeartbeat=lastTelemetry=now; job=Activation; step=0; return;
    }
    if(!hb_cmp(type,HB_TEXT("HEARTBEAT"))) {
      uint32_t ignored;
      if(!schema(mask,(1U<<Boot)|(1U<<Edge)|(1U<<Role)|(1U<<Safety)|(1U<<Uptime))) return;
      if(hb_cmp(v[Role],HB_TEXT("edge"))||(hb_cmp(v[Safety],HB_TEXT("safe"))&&hb_cmp(v[Safety],HB_TEXT("armed")))||!number(v[Uptime],ignored)) { fail(HB_TEXT("INVALID_VALUE")); return; }
      if(!sessionMatches(v)) { fail(armed?HB_TEXT("SESSION_MISMATCH"):HB_TEXT("NOT_READY")); return; } lastHeartbeat=now; job=Beat; return;
    }
    if(!hb_cmp(type,HB_TEXT("QUERY"))) {
      uint16_t required=(1U<<Boot)|(1U<<Edge)|(1U<<Target);
      if(v[Target]&&!hb_cmp(v[Target],HB_TEXT("command"))) required|=(1U<<CommandId);
      if(!schema(mask,required)) return;
      if(!sessionMatches(v)) { fail(armed?HB_TEXT("SESSION_MISMATCH"):HB_TEXT("NOT_READY")); return; }
      if(!hb_cmp(v[Target],HB_TEXT("states"))) { job=Snapshot; step=0; return; }
      uint8_t command[16];
      if(hb_cmp(v[Target],HB_TEXT("command"))||!uuid(v[CommandId],command)) { fail(HB_TEXT("INVALID_VALUE")); return; }
      for(uint8_t i=0;i<RecordCount;++i) if(records[i].used&&!memcmp(records[i].id,command,16)) { selected=i; step=0; job=Record; replayingRecord=true; return; }
      fail(HB_TEXT("UNKNOWN_COMMAND")); return;
    }
    if(!hb_cmp(type,HB_TEXT("COMMAND"))) { command(v,mask,now); return; }
    // ERROR is never echoed. Unsupported inbound message types cannot actuate.
    if(hb_cmp(type,HB_TEXT("ERROR"))) fail(HB_TEXT("UNSUPPORTED_TYPE"));
  }
  void command(char** v,uint16_t mask,uint32_t now) {
    uint8_t operation=AllOff, keyIndex=255;
    if(v[Op]&&!hb_cmp(v[Op],HB_TEXT("set_state"))) operation=SetState;
    else if(v[Op]&&!hb_cmp(v[Op],HB_TEXT("run_for"))) operation=RunFor;
    else if(!v[Op]||hb_cmp(v[Op],HB_TEXT("all_off"))) { fail(HB_TEXT("UNSUPPORTED_OPERATION")); return; }
    uint16_t required=(1U<<Boot)|(1U<<CommandId)|(1U<<Edge)|(1U<<Expiry)|(1U<<Op);
    if(operation!=AllOff) required|=(1U<<Actuator)|(1U<<(operation==RunFor?Duration:StateValue));
    if(!schema(mask,required)) return;
    Command candidate; memset(&candidate,0,sizeof candidate);
    if(!uuid(v[CommandId],candidate.id)||!uuid(v[Edge],candidate.session)||!number(v[Expiry],candidate.expiry)) { fail(HB_TEXT("INVALID_VALUE")); return; }
    if(!sessionMatches(v)) { fail(armed?HB_TEXT("SESSION_MISMATCH"):HB_TEXT("NOT_READY")); return; }
    if(operation!=AllOff) {
      for(uint8_t i=0;i<6;++i) if(!hb_cmp(v[Actuator],actuator(i))) keyIndex=i;
      if(keyIndex==255) { fail(HB_TEXT("UNKNOWN_ACTUATOR")); return; }
      if(operation==SetState) {
        if(keyIndex>=1&&keyIndex<=3) { fail(HB_TEXT("UNSUPPORTED_OPERATION")); return; }
        if(strcmp(v[StateValue],"0")&&strcmp(v[StateValue],"1")) { fail(HB_TEXT("INVALID_VALUE")); return; }
        candidate.target=v[StateValue][0]=='1';
      } else {
        if(!number(v[Duration],candidate.duration)||!candidate.duration||candidate.duration>86400000UL) { fail(HB_TEXT("INVALID_VALUE")); return; }
        candidate.target=1;
      }
    }
    candidate.op=operation; candidate.key=keyIndex; candidate.digest=requestDigest;
    for(uint8_t i=0;i<RecordCount;++i) if(records[i].used&&!memcmp(records[i].id,candidate.id,16)) {
      Command& old=records[i]; selected=i;
      if(old.digest!=candidate.digest||memcmp(old.session,candidate.session,16)||old.expiry!=candidate.expiry||old.duration!=candidate.duration||old.op!=candidate.op||old.key!=candidate.key||old.target!=candidate.target) fail(HB_TEXT("IDEMPOTENCY_CONFLICT"));
      else { job=Record; step=0; replayingRecord=true; } return;
    }
    if(reached(now,candidate.expiry)||uint32_t(candidate.expiry-now)>3600000UL) { fail(HB_TEXT("COMMAND_EXPIRED")); return; }
    if(operation==RunFor&&candidate.duration>cfg.maxOn[keyIndex]) { fail(HB_TEXT("SAFETY_LIMIT")); return; }
    uint8_t activeCount=0, slot=255; uint32_t oldest=0;
    for(uint8_t i=0;i<RecordCount;++i) {
      Command& c=records[i]; if(c.running) ++activeCount;
      if(operation!=AllOff&&c.running&&c.key==keyIndex) { fail(HB_TEXT("BUSY")); return; }
      if(!c.used) slot=i;
    }
    if(operation!=AllOff&&activeCount>=RecordCount-1) { fail(HB_TEXT("BUSY")); return; }
    if(operation==RunFor&&(states&(1U<<keyIndex))) { fail(HB_TEXT("BUSY")); return; }
    if(slot==255) for(uint8_t i=0;i<RecordCount;++i) if(records[i].terminal&&!records[i].pending&&uint32_t(now-records[i].accepted)>=60000UL&&uint32_t(now-records[i].accepted)>=oldest) { oldest=now-records[i].accepted; slot=i; }
    if(slot==255) { fail(HB_TEXT("BUSY")); return; }
    selected=slot; records[slot]=candidate; Command& c=records[slot]; c.used=true; c.accepted=now;
    if(operation==AllOff) { bool ok=allSafe(now,Preempted); c.applied=ok; c.terminal=true; c.ended=now; c.fault=ok?NoFault:HardwareFault; }
    else {
      c.applied=hal.apply(keyIndex,c.target); c.fault=c.applied?NoFault:HardwareFault;
      if(c.applied) { if(c.target) { states|=uint8_t(1U<<keyIndex); onAt[keyIndex]=now; } else states &= uint8_t(~(1U<<keyIndex)); }
      c.running=c.applied&&operation==RunFor; c.terminal=!c.running; c.ended=now;
    }
    if(c.fault==HardwareFault) { initialized=armed=false; allSafe(now,HardwareFault); }
    job=Record; step=0; replayingRecord=false;
  }
  void heartbeat(uint32_t now) {
    start(HB_TEXT("HEARTBEAT")); boot(); edge(); n(HB_TEXT("queue_depth"),0); f(HB_TEXT("role"),HB_TEXT("arduino"));
    f(HB_TEXT("safety"),armed?HB_TEXT("armed"):HB_TEXT("safe")); n(HB_TEXT("uptime_ms"),now); end();
  }
  void state(uint8_t keyIndex,bool value,uint32_t at,const Command* c=nullptr) {
    start(HB_TEXT("STATE")); f(HB_TEXT("actuator_key"),actuator(keyIndex));
    f(HB_TEXT("basis"),HB_TEXT("output_applied")); boot(); if(c) id(*c); if(c) recordEdge(*c); else edge();
    n(HB_TEXT("state"),value?1:0); n(HB_TEXT("uptime_ms"),at); end();
  }
  void recordError(const Command& c,const char* code,const char* stageName,uint32_t at) {
    start(HB_TEXT("ERROR")); if(session[0]&&cfg.boot&&strlen(cfg.boot)==16) boot();
    f(HB_TEXT("code"),code); id(c); if(session[0]&&cfg.boot&&strlen(cfg.boot)==16) recordEdge(c); f(HB_TEXT("scope"),HB_TEXT("command"));
    f(HB_TEXT("stage"),stageName); n(HB_TEXT("terminal"),1); n(HB_TEXT("uptime_ms"),at); end();
  }
  void emit(uint32_t now) {
    if(job==Error) {
      if(selected==254) { Command c; memset(&c,0,sizeof c); memcpy(c.id,errorUuid,16); (void)uuid(session,c.session); recordError(c,errorCode,HB_TEXT("accept"),now); }
      else if(selected!=255) recordError(records[selected],errorCode,HB_TEXT("accept"),now);
      else { start(HB_TEXT("ERROR")); f(HB_TEXT("code"),errorCode); n(HB_TEXT("ref_seq"),ref); f(HB_TEXT("scope"),errorIsLink?HB_TEXT("link"):HB_TEXT("frame")); n(HB_TEXT("terminal"),0); n(HB_TEXT("uptime_ms"),now); end(); }
      job=Idle; return;
    }
    if(job==Handshake) {
      if(step==0) { start(HB_TEXT("READY")); boot(); n(HB_TEXT("capability_count"),12); n(HB_TEXT("dedupe_capacity"),RecordCount); n(HB_TEXT("dedupe_window_ms"),60000UL);
        f(HB_TEXT("device_id"),HB_TEXT("hydrobox_controller")); f(HB_TEXT("firmware"),HB_TEXT("1.0.0-nano")); n(HB_TEXT("max_frame"),512); n(HB_TEXT("version"),1); n(HB_TEXT("watchdog_ms"),5000); end(); }
      else if(step<=6) { uint8_t i=step-1; start(HB_TEXT("CAPABILITY")); f(HB_TEXT("key"),sensor(i)); f(HB_TEXT("kind"),HB_TEXT("sensor")); n(HB_TEXT("min_period_ms"),cfg.telemetryMs); f(HB_TEXT("unit"),unit(i)); end(); }
      else if(step<=12) { uint8_t i=step-7; start(HB_TEXT("CAPABILITY")); f(HB_TEXT("feedback"),HB_TEXT("output")); f(HB_TEXT("key"),actuator(i)); f(HB_TEXT("kind"),HB_TEXT("actuator")); n(HB_TEXT("max_on_ms"),cfg.maxOn[i]); f(HB_TEXT("operations"),i>=1&&i<=3?HB_TEXT("run_for"):HB_TEXT("run_for,set_state")); n(HB_TEXT("safe_state"),0); end(); }
      else { start(HB_TEXT("CAPS_END")); n(HB_TEXT("count"),12); end(); job=Idle; }
      ++step; return;
    }
    if(job==Beat) { heartbeat(now); job=Idle; return; }
    if(job==Activation&&step==0) { heartbeat(now); ++step; return; }
    if(job==Activation||job==Snapshot) { uint8_t i=step-(job==Activation?1:0); state(i,(states&(1U<<i))!=0,now); if(i==5) job=Idle; else ++step; return; }
    if(job==Telemetry) {
      Sample sample=hal.sample(step); start(HB_TEXT("TELEMETRY")); n(HB_TEXT("batch_seq"),batch); n(HB_TEXT("batch_size"),6); boot(); edge();
      if(!sample.present) f(HB_TEXT("error_code"),sample.error?HB_TEXT("SENSOR_ERROR"):HB_TEXT("NOT_CONFIGURED"));
      n(HB_TEXT("index"),step); f(HB_TEXT("sensor_key"),sensor(step)); f(HB_TEXT("status"),sample.present?HB_TEXT("ok"):sample.error?HB_TEXT("error"):HB_TEXT("missing"));
      f(HB_TEXT("unit"),unit(step)); n(HB_TEXT("uptime_ms"),now);
      if(sample.present) { key(HB_TEXT("value")); int32_t value=sample.milli; if(value<0) body('-'); uint32_t absolute=value<0?uint32_t(-(value+1))+1:uint32_t(value); integer(absolute/1000); body('.'); body(char('0'+absolute/100%10)); body(char('0'+absolute/10%10)); body(char('0'+absolute%10)); }
      end(); if(++step==6) job=Idle; return;
    }
    if(job==Record) {
      Command& c=records[selected];
      if(step==0) { start(HB_TEXT("ACK")); boot(); id(c); recordEdge(c); f(HB_TEXT("stage"),HB_TEXT("accepted")); n(HB_TEXT("uptime_ms"),c.accepted); end(); ++step; return; }
      if(step==1) {
        if(c.op==AllOff&&c.applied) {
          if(!replayingRecord) for(uint8_t i=0;i<RecordCount;++i) if(i!=selected&&records[i].pending) { records[i].pending=false; recordError(records[i],faultText(records[i].fault),HB_TEXT("execute"),records[i].ended); return; }
          step=10;
        } else { if(c.applied) { state(c.key,c.target,c.accepted,&c); ++step; return; } ++step; }
      }
      if(step>=10) { uint8_t i=step-10; state(i,false,c.accepted,&c); if(i<5) { ++step; return; } step=2; return; }
      if(step==2&&c.running) { job=Idle; return; }
      if(step==2&&c.op==RunFor&&c.applied&&c.fault!=HardwareFault) { state(c.key,false,c.ended,&c); ++step; return; }
      if(c.fault) recordError(c,faultText(c.fault),HB_TEXT("execute"),c.ended);
      else { start(HB_TEXT("ACK")); f(HB_TEXT("basis"),c.op==AllOff?HB_TEXT("safe_state_applied"):HB_TEXT("output_applied")); boot(); id(c); recordEdge(c); f(HB_TEXT("stage"),HB_TEXT("completed")); n(HB_TEXT("uptime_ms"),c.ended); end(); }
      c.pending=false; job=Idle;
    }
  }
};
}  // namespace hbnano
