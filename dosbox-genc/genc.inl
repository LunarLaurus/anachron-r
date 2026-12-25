/* DOSBox-to-C generator, included by src/cpu/core_normal.cpp.
 *
 *   DOSBOX_GENC=<out.c>       emit C99 for every 16-bit instruction the program executes
 *   DOSBOX_GENC_PROG=<name>   program to record, as in its memory block name (for example Q23)
 *   DOSBOX_GENC_DB=<file>     optional: instructions from earlier runs are loaded and merged
 *
 * Segments are recorded relative to the program's load segment. Every case checks the
 * instruction bytes first, so relocated, unpacked or overwritten code falls back safely.
 */
#include <map>
#include <string>
#include <vector>
#include <capstone/capstone.h>
#include "dos_inc.h"

namespace genc {
static const char *out_path, *db_path, *program;
static std::map<std::pair<Bit32u, std::string>, int> seen;     /* (relseg<<16|ip, bytes) */
static std::vector<bool> fast(1 << 20);                        /* linear addresses already stored */
struct No {};

static std::string fmt(const char *f, ...) {
	char b[512]; va_list a; va_start(a, f); vsnprintf(b, sizeof b, f, a); va_end(a); return b;
}

struct Lift {
	csh h; const cs_insn *i; const cs_x86 *x;
	std::string reg(x86_reg r) {
		static const char *ok[] = {"ax","cx","dx","bx","sp","bp","si","di","al","cl","dl","bl","ah","ch","dh","bh","es","cs","ss","ds"};
		const char *n = cs_reg_name(h, r);
		for (unsigned k = 0; k < sizeof ok / sizeof *ok; k++) if (n && !strcmp(n, ok[k])) return std::string("c->") + n;
		throw No();
	}
	std::string ea(const cs_x86_op &o) {
		std::string s;
		if (o.mem.base != X86_REG_INVALID) s += reg(o.mem.base) + "+";
		if (o.mem.index != X86_REG_INVALID) s += reg(o.mem.index) + "+";
		return "(uint16_t)(" + s + fmt("%u)", (unsigned)(o.mem.disp & 0xffff));
	}
	std::string seg(const cs_x86_op &o) {
		if (o.mem.segment != X86_REG_INVALID) return reg(o.mem.segment);
		return o.mem.base == X86_REG_BP ? "c->ss" : "c->ds";
	}
	std::string rd(const cs_x86_op &o) {
		if (o.size > 2) throw No();
		if (o.type == X86_OP_IMM) return fmt("%u", (unsigned)(o.imm & (x->operands[0].size == 1 ? 0xff : 0xffff)));
		if (o.type == X86_OP_REG) return reg(o.reg);
		return fmt("rd%d(c,", o.size * 8) + seg(o) + "," + ea(o) + ")";
	}
	std::string wr(const cs_x86_op &o, const std::string &v) {
		if (o.size > 2) throw No();
		if (o.type == X86_OP_REG) return reg(o.reg) + "=" + v + ";";
		return fmt("wr%d(c,", o.size * 8) + seg(o) + "," + ea(o) + "," + v + ");";
	}
	std::string body() {
		const cs_x86_op *op = x->operands;
		std::string m = i->mnemonic;
		unsigned nxt = (unsigned)(i->address + i->size) & 0xffff;
		std::string go = fmt("c->ip=%u;", nxt);
		int w = x->op_count ? op[0].size * 8 : 16;
		Bit8u oc = x->opcode[0];
		if (x->prefix[2] == 0x66 || x->prefix[3] == 0x67) throw No();
		if (oc >= 0xa4 && oc <= 0xaf && oc != 0xa8 && oc != 0xa9) {            /* string instructions */
			const char *kind = (oc & 0xfe) == 0xa4 ? "movs" : (oc & 0xfe) == 0xa6 ? "cmps" : (oc & 0xfe) == 0xaa ? "stos"
			                 : (oc & 0xfe) == 0xac ? "lods" : "scas";
			int rep = x->prefix[0] == 0xf3 ? 1 : x->prefix[0] == 0xf2 ? 2 : 0;
			std::string src = x->prefix[1] == 0x26 ? "c->es" : x->prefix[1] == 0x2e ? "c->cs" : x->prefix[1] == 0x36 ? "c->ss" : "c->ds";
			return fmt("str_%s%d(c,", kind, (oc & 1) ? 16 : 8) + src + fmt(",%d);", rep) + go;
		}
		size_t sp = m.rfind(' '); if (sp != std::string::npos) m = m.substr(sp + 1);
		if (m == "mov") return wr(op[0], rd(op[1])) + go;
		if (m == "xchg") return "{uint16_t t=" + rd(op[0]) + ",u=" + rd(op[1]) + ";" + wr(op[0], "u") + wr(op[1], "t") + "}" + go;
		if (m == "lea") return wr(op[0], ea(op[1])) + go;
		if (m == "les" || m == "lds")
			return "{uint16_t a=" + ea(op[1]) + ",s=" + seg(op[1]) + ";" + wr(op[0], "rd16(c,s,a)") + "c->" + m.substr(1) + "=rd16(c,s,(uint16_t)(a+2));}" + go;
		if (m == "add" || m == "adc" || m == "sub" || m == "sbb" || m == "cmp" || m == "and" || m == "or" || m == "xor" || m == "test") {
			std::string a = m == "cmp" ? "sub" : m == "test" ? "and" : m;
			std::string v = "alu_" + a + fmt("%d(c,", w) + rd(op[0]) + "," + rd(op[1]) + ")";
			return (m == "cmp" || m == "test" ? v + ";" : wr(op[0], v)) + go;
		}
		if (m == "inc" || m == "dec" || m == "neg") return wr(op[0], "alu_" + m + fmt("%d(c,", w) + rd(op[0]) + ")") + go;
		if (m == "not") return wr(op[0], "~" + rd(op[0])) + go;
		if (m == "shl" || m == "sal" || m == "shr" || m == "sar" || m == "rol" || m == "ror" || m == "rcl" || m == "rcr") {
			if (m == "sal") m = "shl";
			return wr(op[0], "alu_" + m + fmt("%d(c,", w) + rd(op[0]) + "," + (x->op_count > 1 ? rd(op[1]) : std::string("1")) + ")") + go;
		}
		if (m == "mul" || (m == "imul" && x->op_count == 1)) return "wide_" + m + fmt("%d(c,", w) + rd(op[0]) + ");" + go;
		if (m == "div" || m == "idiv") return "if(!wide_" + m + fmt("%d(c,", w) + rd(op[0]) + "))return 0;" + go;
		if (m == "push") return "{uint16_t v=" + rd(op[0]) + ";push(c,v);}" + go;
		if (m == "pop") return "{uint16_t v=pop(c);" + wr(op[0], "v") + "}" + go;
		if (m == "pushf") return "push(c,c->flags);" + go;
		if (oc == 0x98) return "c->ax=(uint16_t)(int16_t)(int8_t)c->al;" + go;    /* capstone 4 names these cwde/cdq */
		if (oc == 0x99) return "c->dx=(c->ax&0x8000)?0xffff:0;" + go;
		if (oc == 0xc9) return "c->sp=c->bp;c->bp=pop(c);" + go;
		if (oc == 0xc8) {                                                     /* enter size,0 */
			if (i->bytes[i->size - 1]) throw No();
			return fmt("push(c,c->bp);c->bp=c->sp;c->sp-=%u;", (unsigned)(i->bytes[i->size - 3] | i->bytes[i->size - 2] << 8)) + go;
		}
		if (oc == 0x9d) return "c->flags=(uint16_t)(pop(c)&0x0fd5)|2;" + go;
		if (oc == 0x9e) return "c->flags=(uint16_t)((c->flags&0xff00)|(c->ah&0xd5)|2);" + go;
		if (oc == 0x9f) return "c->ah=(uint8_t)(c->flags|2);" + go;
		if (oc == 0xfa) return "c->flags&=~IF;" + go;
		if (oc == 0xfb) return "c->flags|=IF;" + go;
		if (oc == 0x9a || oc == 0xea) {                                       /* direct far call/jump */
			const Bit8u *b = i->bytes + i->size - 4;
			unsigned off = b[0] | b[1] << 8, sg = b[2] | b[3] << 8;
			return (oc == 0x9a ? fmt("push(c,c->cs);push(c,%u);", nxt) : std::string()) + fmt("c->cs=%u;c->ip=%u;", sg, off);
		}
		if (oc == 0xff && (((x->modrm >> 3) & 7) == 3 || ((x->modrm >> 3) & 7) == 5)) {   /* indirect far */
			std::string a = "{uint16_t a=" + ea(op[0]) + ",s=" + seg(op[0]) + ";uint16_t o=rd16(c,s,a),g=rd16(c,s,(uint16_t)(a+2));";
			return a + (((x->modrm >> 3) & 7) == 3 ? fmt("push(c,c->cs);push(c,%u);", nxt) : std::string()) + "c->cs=g;c->ip=o;}";
		}
		if (m == "clc") return "c->flags&=~CF;" + go;
		if (m == "stc") return "c->flags|=CF;" + go;
		if (m == "cmc") return "c->flags^=CF;" + go;
		if (m == "cld") return "c->flags&=~DF;" + go;
		if (m == "std") return "c->flags|=DF;" + go;
		if (m == "nop") return go;
		if (oc == 0xd7) {                                                     /* xlatb */
			std::string sg = x->prefix[1] == 0x26 ? "c->es" : x->prefix[1] == 0x2e ? "c->cs" : x->prefix[1] == 0x36 ? "c->ss" : "c->ds";
			return "c->al=rd8(c," + sg + ",(uint16_t)(c->bx+c->al));" + go;
		}
		static const char *cc[][2] = {{"o","F(OF)"},{"no","!F(OF)"},{"b","F(CF)"},{"ae","!F(CF)"},{"e","F(ZF)"},{"ne","!F(ZF)"},
			{"be","(F(CF)||F(ZF))"},{"a","!(F(CF)||F(ZF))"},{"s","F(SF)"},{"ns","!F(SF)"},{"p","F(PF)"},{"np","!F(PF)"},
			{"l","(F(SF)!=F(OF))"},{"ge","(F(SF)==F(OF))"},{"le","(F(ZF)||F(SF)!=F(OF))"},{"g","(!F(ZF)&&F(SF)==F(OF))"}};
		unsigned target = x->op_count && op[0].type == X86_OP_IMM ? (unsigned)(op[0].imm & 0xffff) : 0;
		if (m[0] == 'j') for (int k = 0; k < 16; k++) if (m.substr(1) == cc[k][0]) return fmt("c->ip=%s?%u:%u;", cc[k][1], target, nxt);
		if (m == "jcxz") return fmt("c->ip=c->cx==0?%u:%u;", target, nxt);
		if (m == "loop") return fmt("c->ip=--c->cx?%u:%u;", target, nxt);
		if (m == "loope") return fmt("c->ip=(--c->cx&&F(ZF))?%u:%u;", target, nxt);
		if (m == "loopne") return fmt("c->ip=(--c->cx&&!F(ZF))?%u:%u;", target, nxt);
		bool indirect_far = oc == 0xff && (((x->modrm >> 3) & 7) == 3 || ((x->modrm >> 3) & 7) == 5);
		if (m == "jmp" && oc != 0xea && !indirect_far)
			return op[0].type == X86_OP_IMM ? fmt("c->ip=%u;", target) : "c->ip=" + rd(op[0]) + ";";
		if (m == "call" && (oc == 0xe8 || (oc == 0xff && !indirect_far))) {
			std::string t = op[0].type == X86_OP_IMM ? fmt("%u", target) : rd(op[0]);
			return "{uint16_t t=" + t + fmt(";push(c,%u);c->ip=t;}", nxt);
		}
		if (m == "ret" || m == "retf")
			return std::string("c->ip=pop(c);") + (m == "retf" ? "c->cs=pop(c);" : "") + (x->op_count ? fmt("c->sp+=%u;", (unsigned)op[0].imm) : "");
		throw No();
	}
};

static std::string hex(const std::string &s) { std::string r; for (size_t k = 0; k < s.size(); k++) r += fmt("%02x", (Bit8u)s[k]); return r; }

static void write_all(void) {
	if (db_path) {
		FILE *f = fopen(db_path, "w");
		if (f) {
			for (std::map<std::pair<Bit32u, std::string>, int>::iterator e = seen.begin(); e != seen.end(); ++e)
				fprintf(f, "%08x %s\n", (unsigned)e->first.first, hex(e->first.second).c_str());
			fclose(f);
		}
	}
	Lift l;
	if (cs_open(CS_ARCH_X86, CS_MODE_16, &l.h) != CS_ERR_OK) return;
	cs_option(l.h, CS_OPT_DETAIL, CS_OPT_ON);
	cs_insn *ins = cs_malloc(l.h);
	std::map<Bit32u, std::string> cases;
	std::map<std::string, int> missed;
	unsigned lifted = 0, total = 0;
	for (std::map<std::pair<Bit32u, std::string>, int>::iterator e = seen.begin(); e != seen.end(); ++e) {
		const uint8_t *code = (const uint8_t *)e->first.second.data();
		size_t size = e->first.second.size(); uint64_t at = e->first.first & 0xffff;
		total++;
		if (!cs_disasm_iter(l.h, &code, &size, &at, ins)) { missed["?"]++; continue; }
		l.i = ins; l.x = &ins->detail->x86;
		try {
			std::string body = l.body(), bytes;
			for (int k = 0; k < ins->size; k++) bytes += fmt("\\x%02x", ins->bytes[k]);
			cases[e->first.first] += fmt("if(is(c,\"%s\",%d)){ /* %s %s */ ", bytes.c_str(), ins->size, ins->mnemonic, ins->op_str) + body + "return 1;}";
			lifted++;
		} catch (No &) { missed[ins->mnemonic]++; }
	}
	FILE *f = fopen(out_path, "w");
	if (!f) return;
	fprintf(f, "/* generated by the DOSBox fork from %u executed instructions */\n#include <string.h>\n#include \"rt.h\"\n"
	           "static int is(CPU*c,const char*b,int n){c->touched=0;return !memcmp(c->mem+lin(c->cs,c->ip),b,(size_t)n);}\n", total);
	std::vector<std::pair<Bit32u, std::string> > v(cases.begin(), cases.end());
	size_t chunks = (v.size() + 1499) / 1500;
	for (size_t n = 0; n < chunks; n++) {
		fprintf(f, "static int s%u(CPU*c,uint32_t k){switch(k){\n", (unsigned)n);
		for (size_t k = n * 1500; k < v.size() && k < (n + 1) * 1500; k++)
			fprintf(f, "case 0x%08xu:%s break;\n", (unsigned)v[k].first, v[k].second.c_str());
		fprintf(f, "}return 0;}\n");
	}
	fprintf(f, "int step16(CPU*c,uint16_t load){uint32_t k=(uint32_t)(uint16_t)(c->cs-load)<<16|c->ip;\n");
	for (size_t n = 0; n < chunks; n++)
		fprintf(f, "if(k<=0x%08xu)return s%u(c,k);\n", (unsigned)v[std::min(v.size(), (n + 1) * 1500) - 1].first, (unsigned)n);
	fprintf(f, "return 0;}\n");
	fclose(f);
	fprintf(stderr, "genc: %u of %u instructions lifted to %s; not lifted:", lifted, total, out_path);
	for (std::map<std::string, int>::iterator e = missed.begin(); e != missed.end(); ++e) fprintf(stderr, " %s:%d", e->first.c_str(), e->second);
	fprintf(stderr, "\n");
}

static void init(void) {
	static bool done = false;
	if (done) return;
	done = true;
	out_path = getenv("DOSBOX_GENC"); program = getenv("DOSBOX_GENC_PROG"); db_path = getenv("DOSBOX_GENC_DB");
	if (!out_path || !program) { out_path = NULL; return; }
	if (db_path) if (FILE *f = fopen(db_path, "r")) {
		unsigned key; char h[64];
		csh dh; cs_insn *one = NULL;
		if (cs_open(CS_ARCH_X86, CS_MODE_16, &dh) == CS_ERR_OK) one = cs_malloc(dh);
		while (fscanf(f, "%x %63s", &key, h) == 2) {
			std::string b; unsigned v;
			for (char *p = h; p[0] && p[1]; p += 2) { sscanf(p, "%2x", &v); b += (char)v; }
			/* a native run's profile gives more than one instruction's worth of bytes: keep the first */
			const uint8_t *code = (const uint8_t *)b.data(); size_t size = b.size(); uint64_t at = key & 0xffff;
			if (one && cs_disasm_iter(dh, &code, &size, &at, one)) b.resize(one->size);
			seen[std::make_pair((Bit32u)key, b)] = 1;
		}
		fclose(f);
	}
	atexit(write_all);
}

/* Called before each instruction that runs in real or virtual-8086 mode. */
static inline void step(Bit16u segment, Bit16u ip, PhysPt at) {
	Bit16u psp = dos.psp();
	Bit16u mcb = psp - 1;
	if (segment < psp || segment >= psp + real_readw(mcb, 3)) return;
	for (int k = 0; k < 8; k++) {                      /* memory block name of the running program */
		Bit8u ch = real_readb(mcb, 8 + k);
		if (toupper(ch) != toupper((Bit8u)program[k])) return;
		if (!ch) break;
	}
	Bit8u raw[15]; for (int k = 0; k < 15; k++) raw[k] = LoadMb(at + k);
	static csh h; static cs_insn *ins;
	if (!ins) { cs_open(CS_ARCH_X86, CS_MODE_16, &h); ins = cs_malloc(h); }
	const uint8_t *code = raw; size_t size = sizeof raw; uint64_t addr = ip;
	if (!cs_disasm_iter(h, &code, &size, &addr, ins)) return;
	Bit32u key = (Bit32u)(Bit16u)(segment - (psp + 0x10)) << 16 | ip;
	seen[std::make_pair(key, std::string((char *)raw, ins->size))] = 1;
}
}
