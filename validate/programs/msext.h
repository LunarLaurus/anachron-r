/* Shim for host gcc only. Maps the Microsoft and Borland keywords that gcc does not know to nothing, so that a
   c89-msext program builds with gcc and prints what the 16-bit compilers print. Not used by the compilers. */
#define far
#define near
#define huge
#define _far
#define _near
#define _huge
#define _cdecl
#define _pascal
#define _fastcall
#define pascal
