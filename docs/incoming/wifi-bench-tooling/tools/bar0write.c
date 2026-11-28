// SPDX-License-Identifier: GPL-2.0-only
/*
 * bar0write - the *approved, capped* SMAC-DTCM write helper for the Hi5622V100 bench.
 *
 * Lane: wifi-bench-tooling (round 163/164 of the Cudy WR3000 v2.0 campaign). HOST-ONLY build;
 * the static ARM binary is deployed to the box as /root/bar0write3 and is used ONLY by the
 * attended SMAC-DTCM lever fire (the wifi-smac-rev lane's F1/F2 fixes).
 *
 * Why: /root/devmem on the box dies with "Illegal instruction", the image's busybox has no
 * devmem applet, and the old bar0write3 was never kept. This is its minimal, safe successor:
 *   - it maps one 4 KiB page of /dev/mem at the page-aligned base of the requested address;
 *   - it writes exactly one 32-bit word (default) or one byte (--byte) and reads it back,
 *     printing "before -> after" for the record;
 *   - it REFUSES anything outside the SMAC-DTCM BAR0 viewport 0x401C0000..0x401D7FFF
 *     (host 0x401C0000..0x401D7FFF == device 0x400000..0x417FFF, the wifi-smac-rev
 *     address_rule), so it cannot touch the MAC registers, the mailbox, the RC misc window
 *     or the firmware RAM by accident;
 *   - it never writes the read-only bench windows and never loops over addresses.
 *
 * Usage:  bar0write3 <phys_addr> <value> [--byte]
 *           phys_addr : 0x401C0000..0x401D7FFF (decimal or 0x hex)
 *           value     : 0..0xFFFFFFFF (word mode) / 0..0xFF (--byte mode)
 * Output: "0x<addr>: 0x<before> -> 0x<after>" (32-bit or 8-bit rendering), plus a VERIFY line.
 * Return: 0 ok+verified, 2 usage/bad value, 3 refused (outside the SMAC-DTCM viewport),
 *         4 /dev/mem, 5 mmap failure, 6 read-back mismatch.
 *
 * SAFETY: write-only to the one allowlisted viewport; a human runs it in an attended fire with
 * the recovery door READY. It is NOT a general-purpose devmem.
 */
#define _FILE_OFFSET_BITS 64
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#define PAGE_BYTES   4096UL
#define SMAC_DTCM_LO 0x401C0000UL
#define SMAC_DTCM_HI 0x401D7FFFUL

static int parse_ul(const char *s, unsigned long *out)
{
	char *end = NULL;
	unsigned long v;

	errno = 0;
	v = strtoul(s, &end, 0);
	if (errno != 0 || end == s || end == NULL || *end != '\0')
		return -1;
	*out = v;
	return 0;
}

int main(int argc, char **argv)
{
	unsigned long addr, value;
	int byte_mode = 0;
	unsigned long page, delta;
	int fd;
	void *map;
	uint8_t *p;
	int rc = 0;

	if (argc < 3 || argc > 4) {
		fprintf(stderr, "usage: %s <phys_addr> <value> [--byte]\n", argv[0]);
		return 2;
	}
	if (parse_ul(argv[1], &addr) != 0 || parse_ul(argv[2], &value) != 0) {
		fprintf(stderr, "bad number\n");
		return 2;
	}
	if (argc == 4) {
		if (strcmp(argv[3], "--byte") != 0) {
			fprintf(stderr, "unknown option: %s\n", argv[3]);
			return 2;
		}
		byte_mode = 1;
		if (value > 0xffUL) {
			fprintf(stderr, "bad byte value: 0x%lx\n", value);
			return 2;
		}
	}
	if (addr < SMAC_DTCM_LO || addr > SMAC_DTCM_HI) {
		fprintf(stderr,
			"refused: 0x%08lx is outside the SMAC-DTCM viewport 0x%08lx..0x%08lx\n",
			addr, SMAC_DTCM_LO, SMAC_DTCM_HI);
		return 3;
	}

	page = addr & ~(PAGE_BYTES - 1);
	delta = addr - page;
	fd = open("/dev/mem", O_RDWR | O_SYNC);
	if (fd < 0) {
		fprintf(stderr, "open /dev/mem: %s\n", strerror(errno));
		return 4;
	}
	map = mmap(NULL, PAGE_BYTES, PROT_READ | PROT_WRITE, MAP_SHARED, fd,
		   (off_t)page);
	if (map == MAP_FAILED) {
		fprintf(stderr, "mmap 0x%08lx: %s\n", page, strerror(errno));
		close(fd);
		return 5;
	}
	p = (uint8_t *)map + delta;

	if (byte_mode) {
		uint8_t before = *p;
		*p = (uint8_t)value;
		if (*p != (uint8_t)value) {
			fprintf(stderr, "0x%08lx: 0x%02x -> 0x%02x readback MISMATCH\n",
				addr, before, *p);
			rc = 6;
		} else {
			printf("0x%08lx: 0x%02x -> 0x%02x VERIFY OK\n", addr, before, *p);
		}
	} else {
		uint32_t before = 0, after = 0;
		memcpy(&before, p, sizeof(before));
		memcpy(p, &(uint32_t){ (uint32_t)value }, sizeof(uint32_t));
		memcpy(&after, p, sizeof(after));
		if (after != (uint32_t)value) {
			fprintf(stderr, "0x%08lx: 0x%08x -> 0x%08x readback MISMATCH\n",
				addr, before, after);
			rc = 6;
		} else {
			printf("0x%08lx: 0x%08x -> 0x%08x VERIFY OK\n", addr, before, after);
		}
	}
	munmap(map, PAGE_BYTES);
	close(fd);
	return rc;
}
