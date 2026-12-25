/* the few things that differ between POSIX and Windows */
#ifdef _WIN32
#include <io.h>
#include <process.h>
#include <direct.h>
#else
#include <unistd.h>
#include <sys/wait.h>
#define O_BINARY 0
#endif
#include <fcntl.h>
#include <sys/stat.h>
#include <dirent.h>
#include <errno.h>
