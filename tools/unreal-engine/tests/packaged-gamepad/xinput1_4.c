/* #2815: a test-only stand-in for XInput1_4.dll, for driving a packaged Windows build with a scripted gamepad.

   The engine delay-loads XInput1_4.dll and imports only XInputGetState and XInputSetState (UE 5.8.4, GameInput off).
   Windows looks for a delay-loaded DLL in the executable's folder first, so this file placed next to a *test copy* of
   UnrealGame-Win64-Shipping.exe becomes pad 0. It has no imports and does nothing by itself: the harness
   (PadShot.cs) writes the pad state into LundenPadBlock with WriteProcessMemory and reads the poll counters back.
   Never ship it: it lives only in the test copy that run.sh makes. No driver, no system change. */
typedef unsigned int u32; typedef unsigned short u16; typedef unsigned char u8; typedef short s16;

/* Layout shared with PadShot.cs. packet..ry is XINPUT_STATE (16 bytes) and is copied as is. */
struct block { u32 magic, connected, packet; u16 buttons; u8 lt, rt; s16 lx, ly, rx, ry; u32 get_calls, set_calls; };
__attribute__((used, aligned(16))) struct block LundenPadBlock = { 0x4450414c /* "LPAD" */, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0 };
#define NOT_CONNECTED 1167u /* ERROR_DEVICE_NOT_CONNECTED */

__attribute__((ms_abi)) u32 XInputGetState(u32 idx, void *state) {
  volatile struct block *b = &LundenPadBlock;
  b->get_calls++;
  if (idx != 0 || !b->connected) return NOT_CONNECTED;
  volatile u8 *d = state; const volatile u8 *s = (const volatile u8 *)&b->packet;
  for (int i = 0; i < 16; i++) d[i] = s[i];
  return 0;
}

__attribute__((ms_abi)) u32 XInputSetState(u32 idx, void *vibration) {
  (void)vibration;
  LundenPadBlock.set_calls++;
  return (idx == 0 && LundenPadBlock.connected) ? 0 : NOT_CONNECTED;
}

__attribute__((ms_abi)) int DllMain(void *h, u32 reason, void *reserved) { (void)h; (void)reason; (void)reserved; return 1; }
