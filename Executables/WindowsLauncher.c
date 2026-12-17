#include <windows.h>
#include <shellapi.h>
static WCHAR script[32768];
int _tls_index;
void WINAPI wWinMainCRTStartup(void) {
    DWORD len = GetModuleFileNameW(NULL, script, 32768);
    while (len && script[len - 1] != L'\\') --len;
    if (len && len < 32700) {
        script[len] = 0;
        lstrcatW(script, L"..\\Speed_Slicer_Gesture\\Play_Windows.cmd");
        if ((INT_PTR)ShellExecuteW(NULL, L"open", script, NULL, NULL, SW_SHOWNORMAL) > 32)
            ExitProcess(0);
    }
    MessageBoxW(NULL, L"Extract the whole repository and keep Executables next to Speed_Slicer_Gesture.", L"Speed Slicer", MB_ICONERROR);
    ExitProcess(1);
}
