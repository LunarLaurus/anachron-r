/* link case: the same name as a tentative definition in another object (common, merged by the linker) */
int counter;
int bump_b(void) { counter += 10; return counter; }
