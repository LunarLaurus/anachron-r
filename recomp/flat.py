"""Give Unicorn flat 32-bit segments (its default stack segment is 16-bit) plus an FS base."""
import struct
from unicorn.x86_const import *

def setup(uc, gdt_at, fs_base=0):
    def desc(base, access, flags=0xC, limit=0xfffff):
        return struct.pack('<Q', (limit & 0xffff) | (base & 0xffffff) << 16 | access << 40 |
                           (limit >> 16 & 0xf) << 48 | flags << 52 | (base >> 24 & 0xff) << 56)
    table = bytes(8) + desc(0, 0x9B) + desc(0, 0x93) + desc(fs_base, 0x93)
    uc.mem_write(gdt_at, table)
    uc.reg_write(UC_X86_REG_GDTR, (0, gdt_at, len(table)-1, 0))
    uc.reg_write(UC_X86_REG_CR0, uc.reg_read(UC_X86_REG_CR0) | 1)
    uc.reg_write(UC_X86_REG_CS, 0x08)
    for r in (UC_X86_REG_SS, UC_X86_REG_DS, UC_X86_REG_ES): uc.reg_write(r, 0x10)
    uc.reg_write(UC_X86_REG_FS, 0x18)
