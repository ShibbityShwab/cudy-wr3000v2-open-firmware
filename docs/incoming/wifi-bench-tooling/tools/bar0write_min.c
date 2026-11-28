// SPDX-License-Identifier: GPL-2.0-only
/*
 * bar0write_min - the no-libc, no-FP SMAC-DTCM write helper (bar0write3's successor).
 *
 * Lane: wifi-bench-tooling (round 167). The hard-float/NEON glibc build of bar0write3 dies
 * with SIGILL on the bench box (the A9/userland has no NEON/VFP for userland; the working
 * bar0read3 carries no FP/SIMD attributes). This file is freestanding: raw ARM EABI syscalls
 * only (openat/mmap2/munmap/write/exit), no libc, compiled with -mgeneral-regs-only so the
 * compiler cannot emit FP/NEON instructions. The only environment assumption is the ARM EABI
 * syscall numbers of the 6.18.60 kernel.
 *
 * Usage:  bar0write3min <phys_addr> <value> [--byte]
 *   phys_addr must be inside the SMAC-DTCM BAR0 viewport 0x401C0000..0x401D7FFF
 *   (host 0x401C0000..0x401D7FFF == device 0x400000..0x417FFF, the wifi-smac-rev rule).
 * Output: "0x<addr>: 0x<before> -> 0x<after> VERIFY OK" (or MISMATCH), "refused ..." on a
 *   capped address, "usage ..." on bad args. Readback is always performed.
 * Return: 0 verified, 2 usage, 3 refused, 4 open, 5 mmap, 6 mismatch.
 *
 * SAFETY: writes only inside the 0x401C0000..0x401D7FFF viewport, one word or one byte,
 * with readback; nothing else is reachable from this program.
 */
typedef unsigned long u32;

#define SYS_exit      1
#define SYS_write     4
#define SYS_open      5
#define SYS_munmap    91
#define SYS_mmap2     192
#define SYS_openat    322

#define AT_FDCWD      (-100)
#define AT_SYSCALL    SYS_openat
#define O_RDWR        2
#define O_SYNC        0x100000
#define PROT_RW       3
#define MAP_SHARED    1
#define PAGE          4096UL
#define SMAC_LO       0x401C0000UL
#define SMAC_HI       0x401D7FFFUL

static inline long sys6(long n, long a, long b, long c, long d, long e, long f)
{
	register long r7 __asm__("r7") = n;
	register long r0 __asm__("r0") = a;
	register long r1 __asm__("r1") = b;
	register long r2 __asm__("r2") = c;
	register long r3 __asm__("r3") = d;
	register long r4 __asm__("r4") = e;
	register long r5 __asm__("r5") = f;
	__asm__ volatile("svc #0"
			 : "+r"(r0)
			 : "r"(r7), "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5)
			 : "memory");
	return r0;
}

static long sys3(long n, long a, long b, long c)
{
	return sys6(n, a, b, c, 0, 0, 0);
}

static void out(const char *s, unsigned long n)
{
	sys3(SYS_write, 1, (long)s, (long)n);
}

/* print a fixed-width hex number, no libc */
static void puthex(unsigned long v, int digits)
{
	static const char hx[] = "0123456789abcdef";
	char b[16];
	int i;

	for (i = 0; i < 16; i++)
		b[i] = '0';
	for (i = digits - 1; i >= 0; i--) {
		b[i] = hx[v & 0xf];
		v >>= 4;
	}
	out("0x", 2);
	out(b, digits);
}

static int parse_ul(const char *s, unsigned long *outv)
{
	unsigned long v = 0, base = 10;
	int any = 0;

	if (s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) {
		base = 16;
		s += 2;
	}
	for (; *s; s++) {
		unsigned long d;
		char c = *s;

		if (c >= '0' && c <= '9')
			d = (unsigned long)(c - '0');
		else if (c >= 'a' && c <= 'f')
			d = (unsigned long)(c - 'a' + 10);
		else if (c >= 'A' && c <= 'F')
			d = (unsigned long)(c - 'A' + 10);
		else
			return -1;
		if (d >= base)
			return -1;
		v = v * base + d;
		any = 1;
	}
	*outv = v;
	return any ? 0 : -1;
}

void cmain(long argc, char **argv)
{
	unsigned long addr, value, page, delta;
	int byte_mode = 0;
	long fd, map;
	unsigned char *p;

	if (argc < 3 || argc > 4 || parse_ul(argv[1], &addr) != 0 ||
	    parse_ul(argv[2], &value) != 0) {
		out("usage: bar0write3min <phys_addr 0x401C0000..0x401D7FFF> <value> [--byte]\n", 74);
		sys3(SYS_exit, 2, 0, 0);
	}
	if (argc == 4) {
		if (argv[3][0] != '-' || argv[3][1] != '-' || argv[3][2] != 'b')
			sys3(SYS_exit, 2, 0, 0);
		byte_mode = 1;
		if (value > 0xffUL) {
			out("bad byte value\n", 15);
			sys3(SYS_exit, 2, 0, 0);
		}
	}
	if (addr < SMAC_LO || addr > SMAC_HI) {
		out("refused: outside the SMAC-DTCM viewport 0x401C0000..0x401D7FFF\n", 62);
		sys3(SYS_exit, 3, 0, 0);
	}

	page = addr & ~(PAGE - 1);
	delta = addr - page;
	if (AT_SYSCALL == SYS_openat)
		fd = sys6(SYS_openat, AT_FDCWD, (long)"/dev/mem", O_RDWR | O_SYNC, 0, 0, 0);
	else
		fd = sys3(SYS_open, (long)"/dev/mem", O_RDWR | O_SYNC, 0);
	if (fd < 0) {
		out("open /dev/mem failed\n", 21);
		sys3(SYS_exit, 4, 0, 0);
	}
	map = sys6(SYS_mmap2, 0, (long)PAGE, PROT_RW, MAP_SHARED, fd, (long)(page >> 12));
	if (map < 0 && map > -4096) {
		out("mmap failed\n", 12);
		sys3(SYS_exit, 5, 0, 0);
	}
	p = (unsigned char *)map + delta;

	if (byte_mode) {
		unsigned char before = *p;
		unsigned long after;

		*p = (unsigned char)value;
		after = *p;
		puthex(addr, 8);
		out(": ", 2);
		puthex(before, 2);
		out(" -> ", 4);
		puthex(after, 2);
		if (after != value) {
			out(" MISMATCH\n", 10);
			sys3(SYS_exit, 6, 0, 0);
		}
		out(" VERIFY OK\n", 11);
	} else {
		unsigned long before, after;

		__asm__ volatile("ldr %0, [%1]" : "=r"(before) : "r"(p));
		__asm__ volatile("str %0, [%1]" : : "r"((u32)value), "r"(p) : "memory");
		__asm__ volatile("ldr %0, [%1]" : "=r"(after) : "r"(p));
		puthex(addr, 8);
		out(": ", 2);
		puthex(before, 8);
		out(" -> ", 4);
		puthex(after, 8);
		if (after != (u32)value) {
			out(" MISMATCH\n", 10);
			sys3(SYS_exit, 6, 0, 0);
		}
		out(" VERIFY OK\n", 11);
	}
	sys3(SYS_munmap, map, (long)PAGE, 0);
	sys3(SYS_exit, 0, 0, 0);
}

/* naked entry: read argc/argv from the initial stack BEFORE any prologue clobbers sp */
__attribute__((naked)) void _start(void)
{
	__asm__ volatile(
		"ldr r0, [sp]\n\t"
		"add r1, sp, #4\n\t"
		"bl cmain\n\t"
		"mov r0, #0\n\t"
		"mov r7, #1\n\t"
		"svc #0\n\t");
}
