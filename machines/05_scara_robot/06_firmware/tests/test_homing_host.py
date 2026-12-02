#!/usr/bin/env python3
"""Exercise the actual HOME implementation against simulated GPIO/stepper I/O.
Run with python3 and a C++17 compiler. This does not compile ESP32 libraries,
certify machine safety or substitute for workholding and a hardware test.
"""
from pathlib import Path
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[1] /
          'esp32/aams_scara_esp32_firmware.ino').read_text()
home = source[source.index('static bool failZHome('):
              source.index('// 11. BLØD')]
guard = source[source.index('bool commandMoveCartesian('):
               source.index('  ScaraIKResult ik = solveScaraIK(x, y, z, phiDeg, elbowRight);')]
sequence = source[source.index('static bool startSequence('):
                  source.index('static void updateSequenceLoop()')]
harness = r'''
#include <cassert>
#include <cstddef>
#include <cstdint>
constexpr int LOW=0,HIGH=1,PIN_TMC_DIAG=14,PIN_ESTOP_NC=32,PIN_Z_EN=27;
constexpr float Z_MAX_MM=215,Z_MIN_MM=55,Z_HOME_SPEED_MM_S=7,Z_STEPS_PER_MM=2,Z_HOME_BACKOFF_MM=2;
constexpr int TMC_SG_THRS=45;
struct {bool active;} g_motion;
bool g_homed,g_demoRunning,g_wpPlaying,g_estopActive,g_estopArmed,g_stallDetected,g_ikError;
float g_curZ;
long g_curZSteps;
int up,down,tripAt,openAt,releaseAt,enable;
bool initialDiag;
int digitalRead(int pin) {
  if(pin==PIN_ESTOP_NC) return up+down >= openAt ? HIGH:LOW;
  return initialDiag || (up>=tripAt && down<releaseAt) ? HIGH:LOW;
}
void digitalWrite(int pin,int val) { if(pin==PIN_Z_EN) enable=val; }
void disableAllOutputs(){g_homed=false;enable=HIGH;}
void delayMicroseconds(unsigned){}
void stepZOnce(bool moveUp){if(moveUp)++up;else ++down;}
struct {void SGTHRS(int){}} tmcDriver;
struct {void println(const char*){} template<class... Ts> void printf(const char*,Ts...) {}} Serial;
struct Waypoint{float x,y,z,phi;bool elbowRight;int grip;bool auxOn;};
const Waypoint *g_seqPtr;
size_t g_seqLen,g_seqIdx;
bool g_seqWaitingDwell;
void reset() {
  up=down=0;tripAt=openAt=999;releaseAt=4;initialDiag=false;
  g_homed=g_demoRunning=g_wpPlaying=g_motion.active=true;
  g_estopActive=g_estopArmed=false; enable=HIGH;
}
'''
cases = r'''
int main(){
  reset(); assert(!homeZAxisSensorless()); assert(!g_homed && !g_motion.active && !g_demoRunning && !g_wpPlaying && down==0 && up==370 && enable==LOW);
  assert(!commandMoveCartesian(0,0,0,0,false));
  Waypoint wp{}; assert(!startSequence(&wp,1,true));
  reset(); tripAt=20; assert(homeZAxisSensorless()); assert(g_homed && !g_motion.active && up==20 && down==4 && g_curZ==Z_MAX_MM);
  assert(commandMoveCartesian(0,0,0,0,false));
  assert(startSequence(&wp,1,true));
  reset(); openAt=0; assert(!homeZAxisSensorless()); assert(up==0 && down==0 && g_estopActive && enable==HIGH);
  reset(); initialDiag=true; assert(!homeZAxisSensorless()); assert(up==0 && !g_homed);
  reset(); tripAt=2; assert(!homeZAxisSensorless()); assert(up==2 && down==0 && !g_homed);
  reset(); tripAt=20; releaseAt=9; assert(!homeZAxisSensorless()); assert(down==4 && !g_homed);
  reset(); tripAt=20; openAt=22; assert(!homeZAxisSensorless()); assert(up==20 && down==2 && g_estopActive && !g_homed && enable==HIGH);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    p = Path(tmp)
    (p/'test.cpp').write_text(harness + home + guard + 'return true;\n}\n' + sequence + cases)
    subprocess.run(['c++', '-std=c++17', str(p/'test.cpp'), '-o', str(p/'test')], check=True)
    subprocess.run([str(p/'test')], check=True)
print('OK: missing/stuck/early DIAG, NC open and interrupted, reference, move and demo gates')
