// abre o jogo original ja com o BLEACH-Online.dll, sem copiar nada para a pasta dele
#include <windows.h>
#include <stdio.h>
#include <string.h>
static int erro(const char *t) { char b[400]; snprintf(b, 400, "%s\n(codigo %lu)", t, GetLastError()); MessageBoxA(0, b, "BLEACH-Online", MB_ICONERROR); return 1; }
int WINAPI WinMain(HINSTANCE a, HINSTANCE b, LPSTR linha, int d) {
    char eu[MAX_PATH], ini[MAX_PATH], jogo[MAX_PATH], exe[MAX_PATH + 40], dll[MAX_PATH]; GetModuleFileNameA(0, eu, MAX_PATH); *strrchr(eu, '\\') = 0;
    snprintf(ini, MAX_PATH, "%s\\BLEACH-Online.ini", eu); snprintf(dll, MAX_PATH, "%s\\BLEACH-Online.dll", eu);
    GetPrivateProfileStringA("jogo", "pasta", "", jogo, MAX_PATH, ini); snprintf(exe, sizeof exe, "%s\\BLEACH_Rebirth_of_Souls.exe", jogo);
    if (GetFileAttributesA(exe) == INVALID_FILE_ATTRIBUTES) return erro("Nao achei o jogo. Confira a pasta no BLEACH-Online.ini.");
    if (!FindWindowA("vguiPopupWindow", 0) && !FindWindowA("SDL_app", "Steam")) { HKEY k; DWORD v = 0, t = 4; if (!RegOpenKeyA(HKEY_CURRENT_USER, "Software\\Valve\\Steam\\ActiveProcess", &k)) RegQueryValueExA(k, "pid", 0, 0, (BYTE *)&v, &t); if (!v) return erro("Abra a Steam primeiro."); }
    SetEnvironmentVariableA("SteamAppId", "1689620"); SetEnvironmentVariableA("SteamGameId", "1689620");
    STARTUPINFOA s = {sizeof s}; PROCESS_INFORMATION p; char cmd[MAX_PATH + 50]; snprintf(cmd, sizeof cmd, "\"%s\"", exe);
    if (!CreateProcessA(exe, cmd, 0, 0, FALSE, CREATE_SUSPENDED, 0, jogo, &s, &p)) return erro("O jogo nao abriu.");
    void *m = VirtualAllocEx(p.hProcess, 0, MAX_PATH, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE); DWORD ok = 0; HANDLE t = 0;
    if (m && WriteProcessMemory(p.hProcess, m, dll, strlen(dll) + 1, 0)) t = CreateRemoteThread(p.hProcess, 0, 0, (LPTHREAD_START_ROUTINE)(void *)GetProcAddress(GetModuleHandleA("kernel32.dll"), "LoadLibraryA"), m, 0, 0);
    if (t) { WaitForSingleObject(t, 30000); GetExitCodeThread(t, &ok); }
    if (!ok) { TerminateProcess(p.hProcess, 1); return erro("O plugin nao carregou no jogo."); }
    ResumeThread(p.hThread); return 0;
}
