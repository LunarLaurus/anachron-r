"""Stdcall argument bytes of the KERNEL32 functions that the standard PE passes import by name.
Values are the Win32 prototypes (the callee pops its arguments, so the decorated name carries @bytes)."""
ARGBYTES = {
    'CloseHandle': 4, 'CreateFileA': 28, 'CreateProcessA': 40, 'DeleteFileA': 4, 'DuplicateHandle': 28,
    'ExitProcess': 4, 'FileTimeToLocalFileTime': 8, 'FileTimeToSystemTime': 8, 'FindClose': 4,
    'FindFirstFileA': 8, 'FindNextFileA': 8, 'FlushFileBuffers': 4, 'GetCommandLineA': 0,
    'GetConsoleMode': 8, 'GetCurrentDirectoryA': 8, 'GetCurrentProcess': 0, 'GetCurrentProcessId': 0,
    'GetDriveTypeA': 4, 'GetEnvironmentStrings': 0, 'GetExitCodeProcess': 8, 'GetFileAttributesA': 4,
    'GetFileInformationByHandle': 8, 'GetFileType': 4, 'GetLastError': 0, 'GetLocalTime': 4,
    'GetLogicalDrives': 0, 'GetModuleFileNameA': 12, 'GetModuleHandleA': 4, 'GetProcAddress': 8,
    'GetProcessHeap': 0, 'GetStartupInfoA': 4, 'GetStdHandle': 4, 'GetSystemTime': 4, 'GetVersion': 0,
    'HeapAlloc': 12, 'HeapFree': 12, 'HeapReAlloc': 16, 'HeapSize': 12, 'MoveFileA': 8, 'ReadFile': 20, 'RtlUnwind': 16,
    'SetConsoleCtrlHandler': 8, 'SetConsoleMode': 8, 'SetCurrentDirectoryA': 4, 'SetEndOfFile': 4,
    'SetEnvironmentVariableA': 8, 'SetFilePointer': 16, 'SetHandleCount': 4, 'SetStdHandle': 8,
    'UnhandledExceptionFilter': 4, 'CreateFileW': 28, 'GetCPInfo': 8, 'GetDateFormatA': 24, 'GetFileAttributesW': 4,
    'GetLocaleInfoA': 16, 'GetLocaleInfoW': 16, 'GetOEMCP': 0, 'GetShortPathNameA': 12, 'GetStringTypeW': 16, 'GetSystemTimeAsFileTime': 4, 'GetThreadLocale': 0,
    'GetTimeZoneInformation': 4, 'GetVersionExA': 4, 'LoadLibraryExA': 12, 'LocalAlloc': 8, 'LocalFree': 4, 'TlsAlloc': 0, 'TlsFree': 4,
    'TlsGetValue': 4, 'TlsSetValue': 8, 'VirtualQuery': 12, 'WideCharToMultiByte': 32, 'CharToOemA': 8, 'LoadStringA': 16,
    'IIDFromString': 8, 'RegCloseKey': 4, 'RegOpenKeyExA': 20, 'RegQueryValueExA': 24, 'EnterCriticalSection': 4, 'LeaveCriticalSection': 4, 'InitializeCriticalSection': 4,
    'GetCurrentThreadId': 0, 'FreeLibrary': 4, 'LoadLibraryA': 4, 'GetACP': 0, 'GlobalMemoryStatus': 4, 'IsDBCSLeadByteEx': 8,
    'MultiByteToWideChar': 24, 'VirtualProtect': 16, 'MessageBoxA': 16, 'EnumThreadWindows': 12, 'VirtualAlloc': 16, 'VirtualFree': 12, 'FileTimeToDosDateTime': 12, 'GetEnvironmentVariableA': 12, 'GetFullPathNameA': 16,
    'GetSystemInfo': 4, 'GetVolumeInformationA': 32, 'RaiseException': 16, 'WaitForSingleObject': 8, 'WriteFile': 20, 'GetFileSize': 8, 'GetFileTime': 16,
    # what Borland 5.5's side tools add
    'RegCreateKeyExA': 36, 'RegQueryInfoKeyA': 48, 'CreateThread': 24, 'DosDateTimeToFileTime': 12, 'GetExitCodeThread': 8,
    'GetThreadPriority': 4, 'GetUserDefaultLangID': 0, 'CreateDirectoryA': 8, 'LocalFileTimeToFileTime': 8,
    'OutputDebugStringA': 4, 'RemoveDirectoryA': 4, 'ResumeThread': 4, 'SuspendThread': 4, '_lclose': 4, '_lopen': 8,
    'lstrcmpiA': 8, 'lstrcpyA': 8, 'lstrlenA': 4, 'lstrlenW': 4, 'OemToCharA': 8, 'GetSystemMetrics': 4,
    'CharUpperBuffA': 8, 'CharUpperA': 4, 'CharLowerA': 4, 'DeleteFileW': 4, 'EnumResourceLanguagesA': 20,
    'EnumResourceNamesA': 16, 'EnumResourceTypesA': 12, 'FindResourceA': 12, 'FindResourceExA': 16, 'LoadResource': 8,
    'SizeofResource': 8, 'GetTickCount': 0, 'FlushViewOfFile': 8, 'SetFileAttributesA': 8, 'ReadProcessMemory': 20,
    # what Visual C++ 5 and 6 and MSVCRT add
    'HeapCreate': 12, 'HeapDestroy': 4, 'HeapValidate': 12, 'DisableThreadLibraryCalls': 4, 'DeleteCriticalSection': 4,
    'FreeEnvironmentStringsA': 4, 'FreeEnvironmentStringsW': 4, 'IsValidLocale': 8, 'IsValidCodePage': 4,
    'InterlockedIncrement': 4, 'InterlockedDecrement': 4, 'InterlockedExchange': 8, 'SetErrorMode': 4,
    'SetUnhandledExceptionFilter': 4, 'IsBadReadPtr': 8, 'IsBadWritePtr': 8, 'IsBadCodePtr': 4, 'SetLastError': 4,
    'GetEnvironmentStringsW': 0, 'GetUserDefaultLCID': 0, 'GetCurrentThread': 0, 'GetStringTypeA': 20,
    'LCMapStringA': 24, 'LCMapStringW': 24, 'GetCommandLineW': 0, 'GetDiskFreeSpaceA': 20,
    'CreateSemaphoreA': 16, 'ReleaseSemaphore': 12, 'Sleep': 4, 'UnmapViewOfFile': 4, 'CreateFileMappingA': 24,
    'MapViewOfFile': 20, 'MapViewOfFileEx': 24, 'FormatMessageA': 28, 'SetFileTime': 16, 'DebugBreak': 0,
    'GetConsoleScreenBufferInfo': 8, 'SystemTimeToFileTime': 8, 'SetThreadPriority': 8, 'CLSIDFromString': 8, 'CharNextA': 4, 'wsprintfA': 0, 'SendMessageA': 16, 'GetTickCount': 0, 'CopyFileA': 12, 'GetTempPathA': 8, 'GetTempFileNameA': 16, 'SearchPathA': 24, 'CoInitialize': 4, 'CoUninitialize': 0,
    # Visual C++ 7.1 and its run-time
    'CompareStringA': 24, 'CompareStringW': 24,
    'CryptAcquireContextA': 20, 'CryptGenRandom': 12, 'CryptReleaseContext': 8, 'Beep': 8, 'CopyFileW': 12, 'CreateDirectoryW': 8,
    'CreateFileMappingW': 24, 'CreateMutexA': 12, 'CreatePipe': 16, 'CreateProcessW': 40, 'DeviceIoControl': 32,
    'EnumSystemLocalesA': 8, 'ExitThread': 4, 'ExpandEnvironmentStringsA': 12, 'ExpandEnvironmentStringsW': 12,
    'FindFirstFileW': 8, 'FindNextFileW': 8, 'FormatMessageW': 28, 'GetComputerNameA': 8, 'GetConsoleCP': 0,
    'GetConsoleOutputCP': 0, 'GetCurrentDirectoryW': 8, 'GetDiskFreeSpaceExA': 16, 'GetDriveTypeW': 4,
    'GetFullPathNameW': 16, 'GetLongPathNameW': 12, 'GetFileAttributesExA': 12, 'FindResourceW': 12, 'LockResource': 4, 'UuidCreate': 4, 'SysFreeString': 4, 'SysAllocString': 4, 'GetErrorInfo': 8, 'GlobalLock': 4, 'GlobalHandle': 4, 'GlobalUnlock': 4, 'GlobalFlags': 4, 'GlobalFree': 4, 'GlobalSize': 4, 'GlobalAlloc': 8, 'GlobalReAlloc': 12, '_lread': 12, '_llseek': 12, '_lcreat': 8, 'lstrcatA': 8, 'lstrcmpA': 8, 'IsCharAlphaA': 4, 'IsCharAlphaNumericA': 4, 'CharLowerBuffA': 8, 'GetKeyboardType': 4, 'CreateEventA': 16, 'EnumCalendarInfoA': 16, 'DestroyWindow': 4, 'FreeResource': 4, 'SysStringLen': 4, 'SysAllocStringLen': 8, 'SysReAllocStringLen': 12, 'VariantClear': 4, 'VariantCopyInd': 8, 'VariantChangeTypeEx': 20, 'CreateIcon': 28, 'CreateCursor': 28, 'StringFromGUID2': 12, 'CheckSumMappedFile': 16, 'GetModuleFileNameW': 12, 'GetNumberOfConsoleInputEvents': 8, 'GetShortPathNameW': 12,
    'GetTimeFormatA': 24, 'HeapCompact': 8, 'HeapWalk': 8, 'InitializeCriticalSectionAndSpinCount': 8, 'IsDBCSLeadByte': 4,
    'LockFile': 20, 'MoveFileW': 8, 'OpenEventA': 12, 'OpenFileMappingA': 12, 'QueryPerformanceCounter': 4,
    'ReleaseMutex': 4, 'RemoveDirectoryW': 4, 'SetCurrentDirectoryW': 4, 'SetEnvironmentVariableW': 8, 'SetEvent': 4,
    'SetFileAttributesW': 8, 'SetProcessWorkingSetSize': 12, 'TerminateProcess': 8, 'UnlockFile': 20,
    'WaitForMultipleObjects': 16, 'WriteConsoleA': 20, 'WriteConsoleW': 20, 'lstrcpynA': 12, 'LoadStringW': 16,
}

def decorated(name):
    """'_Name@N' as the host's dispatch expects it (leading underscore, argument bytes after @)."""
    return f'_{name}@{ARGBYTES[name]}'
