import re


def setup_country(self, info, lang):
    """
        info: "044,850"
        lang: "en_GB"
    """

    # Modify the config.sys (FDPP has country setup built in)
    if 'FDPP' not in self.version:
        contents = (self.workdir / self.confsys).read_text()
        self.mkfile(self.confsys, f"country={info},c:\\country.sys\n" + contents, newline="\r\n")
        env = None
    else:
        if not self.country_sys:
            self.unTarOrSkip("FR-DOS-1.30.tar", [
                ("country.sys", "68b3d7f5cbf3321445602206935742be5737f5af"),
            ])
        env = {"LANG": f"{lang}.UTF-8"}

    return env


def get_country(self, func):
    self.mkbat_testit(f"getcntry {func}")
    self.mkcom_with_ia16("getcntry", r"""\
#include <dos.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>

struct cinfo_s {
  uint16_t fmt_date;
  char sym_currency[5];
  char sep_thousand[2];
  char sep_decimal[2];
  char sep_date[2];
  char sep_time[2];
  uint8_t fmt_currency;
  uint8_t num_curdigits;
  uint8_t fmt_time;
  void __far *func_upcase; // (FAR CALL, AL = character to map to upper case [>= 80h])
  char sep_datalist[2];
  uint8_t reserved[10];
} __attribute__((packed)) cinfo;

struct {
  uint8_t info_id;
  uint16_t info_size;
  uint16_t country_id;
  uint16_t codepage;
  struct cinfo_s cinfo;
  uint8_t padding[20];
} __attribute__((packed)) cinfo6501;

uint8_t call_far_with_al(uint16_t seg, uint16_t offset, uint8_t input_al) {
  uint8_t output_al;

  // Create a 4-byte far address structure for the indirect lcall
  struct {
    uint16_t off;
    uint16_t seg;
  } __attribute__((packed)) far_addr = { offset, seg };

  asm volatile (
    "lcall *%2"
    : "=a" (output_al)
    : "0" (input_al), "m" (far_addr)
    : "cc", "memory"
  );

  return output_al;
}


int main(int argc, char *argv[])
{
  union REGS r = {};
  struct SREGS rs;
  char mychar;
  struct cinfo_s *c;

  if (argc < 2) {
    printf("FAIL: Missing argument (38|6501)\n");
    return 1;
  }

  if (strcmp(argv[1], "38") == 0) {
    memset(&cinfo, 0x90, sizeof cinfo);

    segread(&rs);

    r.x.ax = 0x3800;  /* get */
    rs.ds = FP_SEG(&cinfo);
    r.x.dx = FP_OFF(&cinfo);
    intdosx(&r, &r, &rs);
    if (r.x.cflag != 0) {
      printf("FAIL: On get (AX=0x%04x)\n", r.x.ax);
      return 1;
    }

    c = &cinfo;

  } else if (strcmp(argv[1], "6501") == 0) {

    memset(&cinfo6501, 0x90, sizeof cinfo6501);

    segread(&rs);

    r.x.ax = 0x6501;  /* get */
    r.x.bx = 0xffff;  /* code page */
    r.x.cx = sizeof cinfo6501;
    r.x.dx = 0xffff;  /* country ID */
    rs.es = FP_SEG(&cinfo6501);
    r.x.di = FP_OFF(&cinfo6501);
    intdosx(&r, &r, &rs);
    if (r.x.cflag != 0) {
      printf("FAIL: On get (AX=0x%04x)\n", r.x.ax);
      return 1;
    }
    printf("INFO: size of country info received = '%d'\n", r.x.cx);

    c = &cinfo6501.cinfo;

    printf("INFO: info_id = '%d'\n", cinfo6501.info_id);
    printf("INFO: info_size = '%d'\n", cinfo6501.info_size);
    printf("INFO: country_id = '%d'\n", cinfo6501.country_id);
    printf("INFO: codepage = '%d'\n", cinfo6501.codepage);

  } else {
    printf("FAIL: Invalid argument '%s' != (38|6501)\n", argv[1]);
    return 1;
  }

  printf("INFO: fmt_date = '%d'\n", c->fmt_date);

  printf("INFO: sym_currency = '0x%02x,0x%02x,0x%02x,0x%02x,0x%02x'\n",
      c->sym_currency[0] & 0xff,
      c->sym_currency[1] & 0xff,
      c->sym_currency[2] & 0xff,
      c->sym_currency[3] & 0xff,
      c->sym_currency[4] & 0xff);

  printf("INFO: sep_thousand = '%s'\n", c->sep_thousand);
  printf("INFO: sep_decimal = '%s'\n", c->sep_decimal);
  printf("INFO: sep_date = '%s'\n", c->sep_date);
  printf("INFO: sep_time = '%s'\n", c->sep_time);

  printf("INFO: fmt_currency = '%u'\n", c->fmt_currency);
  printf("INFO: num_curdigits = '%u'\n", c->num_curdigits);
  printf("INFO: fmt_time = '%u'\n", c->fmt_time);

  printf("INFO: func_upcase = '%04X:%04X'\n", FP_SEG(c->func_upcase), FP_OFF(c->func_upcase));

  printf("INFO: sep_datalist = '%s'\n", c->sep_datalist);

  // Let's call the upcase routine.
  mychar = call_far_with_al(FP_SEG(c->func_upcase), FP_OFF(c->func_upcase), 'b');
  printf("INFO: upcased_char = '%c'\n", mychar);

  return 0;
}
""")

    results = self.runDosemu("testit.bat", env=setup_country(self, "044,850", "en_GB"))

    if (func == '6501'):
        self.assertIn("INFO: info_id = '1'", results)
        if 'FR-DOS' in self.prettyname or 'FDPP' in self.version:
            self.assertIn("INFO: info_size = '28'", results)  # No reserved area in structure
        else:
            self.assertIn("INFO: info_size = '38'", results)
        self.assertIn("INFO: country_id = '44'", results)
        self.assertRegex(results, r"INFO: codepage = '85[08]'")  # 858 is 850 + euro

    self.assertIn("INFO: fmt_date = '1'", results)

    self.assertIn("INFO: sym_currency = '0x9c,", results)  # '£'
    self.assertIn("INFO: sep_thousand = ','", results)
    self.assertIn("INFO: sep_decimal = '.'", results)
    self.assertIn("INFO: sep_date = '/'", results)
    self.assertIn("INFO: sep_time = ':'", results)

    self.assertIn("INFO: fmt_currency = '0'", results)
    self.assertIn("INFO: num_curdigits = '2'", results)
    self.assertIn("INFO: fmt_time = '1'", results)

    # MSDOS doesn't upcase chars < 0x80, so the actual check is not great, but the
    # main thing is that we called the upcase routine and didn't crash which can
    # give us confidence that the pointer is good.
    m = re.search(r"INFO: upcased_char = '(.)'", results)
    self.assertIsNotNone(m, results)
    self.assertIn(m.group(1), 'Bb', results)

    self.assertIn("INFO: sep_datalist = ','", results)


def get_country_table(self, func):
    self.mkbat_testit(f"getcntry {func}")
    self.mkcom_with_ia16("getcntry", r"""\
#include <dos.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>

struct table_s {
  uint16_t size;
  uint8_t bytes[256];
} __attribute__((packed));

struct {
  uint8_t info_id;
  struct table_s __far *table;
} __attribute__((packed)) cinfo;

int main(int argc, char *argv[])
{
  union REGS r = {};
  struct SREGS rs;
  char buf[256];
  int handle;
  unsigned int bytes_written;

  if (argc < 2) {
    printf("FAIL: Missing argument (FUNC)\n");
    return 1;
  }

  if (strcmp(argv[1], "FUNC") == 0) {
    memset(&cinfo, 0x90, sizeof cinfo);

    segread(&rs);

    r.x.ax = 0xFUNC;  /* get */
    r.x.bx = 0xffff;  /* code page */
    r.x.cx = sizeof cinfo;
    r.x.dx = 0xffff;  /* country ID */
    rs.es = FP_SEG(&cinfo);
    r.x.di = FP_OFF(&cinfo);
    intdosx(&r, &r, &rs);
    if (r.x.cflag != 0) {
      printf("FAIL: On get (AX=0x%04x)\n", r.x.ax);
      return 1;
    }
    printf("INFO: size of country info received = '%d'\n", r.x.cx);

    printf("INFO: info_id = '%d'\n", cinfo.info_id);
    printf("INFO: table = '%04X:%04X'\n", FP_SEG(cinfo.table), FP_OFF(cinfo.table));

    if (cinfo.info_id == 5) {
      /* filename character table: small, variable sized */
      if (cinfo.table->size > sizeof cinfo.table->bytes) {
        printf("FAIL: Odd table size (0x%04x)\n", cinfo.table->size);
        return 1;
      }
    } else if (cinfo.table->size != 0x80 && cinfo.table->size != 0x100) {
      printf("FAIL: Odd table size (0x%04x)\n", cinfo.table->size);
      return 1;
    }

    if ( _dos_creat("table.dat", _A_NORMAL, &handle) != 0) {
      printf("FAIL: Couldn't open 'table.dat'\n");
      return 2;
    }
    if (_dos_write(handle, cinfo.table->bytes, cinfo.table->size, &bytes_written) != 0) {
      printf("FAIL: Couldn't write to 'table.dat'\n");
      return 2;
    }
    _dos_close(handle);

  } else {
    printf("FAIL: Invalid argument '%s' != (FUNC)\n", argv[1]);
    return 1;
  }

  return 0;
}
""".replace("FUNC", func))

    results = self.runDosemu("testit.bat", env=setup_country(self, "044,850", "en_GB"))

    self.assertIn("INFO: info_id = '%s'" % func[3], results)

    try:
        file = self.workdir / "table.dat"
        table = file.read_bytes().decode('cp850')
    except FileNotFoundError:
        raise self.failureException("FAIL: 'table.dat' not created\n") from None

    if func == '6502':    # Uppercase table
        self.assertEqual(len(table), 128)
        self.assertEqual(table['ñ'.encode('cp850')[0] - 0x80], 'Ñ')
    elif func == '6504':  # Uppercase filename table
        self.assertEqual(len(table), 128)
        self.assertEqual(table['ö'.encode('cp850')[0] - 0x80], 'Ö')
    elif func == '6505':  # Filename character table (table.dat has no size word)
        if self.prettyname in ('FR-DOS-1.20', 'FR-DOS-1.30'):
            # Historically FreeDOS was incorrect, but nothing seems to care
            hdr = (0x8e, 0x41, 0xee)
        else:
            # Undocumented but MSDOS 3.30 - 7.10 and OpenDOS 7.01 have these values
            hdr = (0x01, 0x00, 0x02)
        data = file.read_bytes()
        self.assertGreaterEqual(len(data), 8)
        self.assertEqual(data[0], hdr[0])
        self.assertEqual(data[1], 0x00)                     # lowest permissible character
        self.assertEqual(data[2], 0xff)                     # highest permissible character
        self.assertEqual(data[3], hdr[1])
        self.assertEqual((data[4], data[5]), (0x00, 0x20))  # excluded range: controls and space
        self.assertEqual(data[6], hdr[2])
        self.assertEqual(data[7], len(data) - 8)            # number of terminator characters
        self.assertEqual(set(data[8:]), set(b'."/\\[]:|<>+=;,'))

    self.assertNotIn("FAIL:", results)

def get_country_invalid(self):
    self.mkbat_testit("getcntry")
    self.mkcom_with_ia16("getcntry", r"""\
#include <dos.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>

struct {
  uint8_t info_id;
  uint16_t info_size;
  uint16_t country_id;
  uint16_t codepage;
  uint8_t data[64];
} __attribute__((packed)) cinfo6501;

static void try_get(const char *tag, uint16_t cp, uint16_t country)
{
  union REGS r = {};
  struct SREGS rs;
  unsigned i, modified = 0;

  memset(&cinfo6501, 0x90, sizeof cinfo6501);

  segread(&rs);

  r.x.ax = 0x6501;  /* get general country info */
  r.x.bx = cp;
  r.x.cx = sizeof cinfo6501;
  r.x.dx = country;
  rs.es = FP_SEG(&cinfo6501);
  r.x.di = FP_OFF(&cinfo6501);
  intdosx(&r, &r, &rs);

  printf("INFO: %s cflag = '%d'\n", tag, r.x.cflag != 0);
  printf("INFO: %s error_ax = '0x%04x'\n", tag, r.x.ax);

  for (i = 0; i < sizeof cinfo6501; i++)
    if (((uint8_t *)&cinfo6501)[i] != 0x90)
      modified++;
  printf("INFO: %s buffer_bytes_modified = '%u'\n", tag, modified);
}

int main(void)
{
  /* invalid code page (0x0437 = 1079 decimal), current country */
  try_get("badcodepage", 0x0437, 0xffff);

  /* valid code page (850 decimal), invalid country ID */
  try_get("badcountry", 850, 0xfffe);

  return 0;
}
""")

    results = self.runDosemu("testit.bat", env=setup_country(self, "044,850", "en_GB"))

    # Both calls must fail and with the expected error codes
    self.assertIn("INFO: badcodepage cflag = '1'", results)
    self.assertIn("INFO: badcountry cflag = '1'", results)
    self.assertIn("INFO: badcodepage error_ax = '0x0001'", results)
    self.assertIn("INFO: badcountry error_ax = '0x0001'", results)


def get_codepage(self):
    self.mkbat_testit("getcp")
    self.mkcom_with_ia16("getcp", r"""\
#include <dos.h>
#include <stdio.h>

int main(void)
{
  union REGS r = {};

  r.x.ax = 0x6601;  /* get global code page */
  intdos(&r, &r);
  if (r.x.cflag != 0) {
    printf("FAIL: On get (AX=0x%04x)\n", r.x.ax);
    return 1;
  }

  printf("INFO: active codepage = '%u'\n", r.x.bx);
  printf("INFO: system codepage = '%u'\n", r.x.dx);

  return 0;
}
""")

    results = self.runDosemu("testit.bat", env=setup_country(self, "044,850", "en_GB"))

    self.assertRegex(results, r"INFO: active codepage = '85[08]'")  # 858 is 850 + euro
    self.assertIn("INFO: system codepage = '437'", results)

    self.assertNotIn("FAIL:", results)


def get_country_upcase(self, func):

    if func == '6520':
        itxt = "abcxyz019 ñáéíóúüç ÑÁ ¿¡"
        otxt = "ABCXYZ019 ÑÁÉÍÓÚÜÇ ÑÁ ¿¡"
        info = "034,850"
        lang = "es_ES"
    elif func == '6521':
        itxt = "ёж в кустах съел ещё 19 грибов"
        otxt = "ЁЖ В КУСТАХ СЪЕЛ ЕЩЁ 19 ГРИБОВ"
        info = "007,866"
        lang = "ru_RU"
    elif func == '6522':
        itxt = "zażółć gęślą jaźń 123"
        otxt = "ZAŻÓŁĆ GĘŚLĄ JAŹŃ 123"
        info = "048,852"
        lang = "pl_PL"

    cp = f"cp{info.split(',')[1]}"
    values = ", ".join("0x%02x" % b for b in itxt.encode(cp))

    self.mkbat_testit(f"ucase {func}")
    self.mkcom_with_ia16("ucase", r"""\
#include <dos.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>

static const uint8_t input[] = { @INPUT@ };
static uint8_t buf[sizeof input + 1];

int main(int argc, char *argv[])
{
  union REGS r = {};
  struct SREGS rs;
  unsigned i;

  if (argc < 2) {
    printf("FAIL: Missing argument (6520|6521|6522)\n");
    return 1;
  }

  memcpy(buf, input, sizeof input);
  buf[sizeof input] = 0;  /* terminator for 6522, and a guard for 6521 */

  if (strcmp(argv[1], "6520") == 0) {
    for (i = 0; i < sizeof input; i++) {
      r.x.ax = 0x6520;  /* capitalize character */
      r.x.dx = input[i];
      intdos(&r, &r);
      if (r.x.cflag != 0) {
        printf("FAIL: On capitalize of 0x%02x (AX=0x%04x)\n", input[i], r.x.ax);
        return 1;
      }
      buf[i] = r.h.dl;
    }

  } else if (strcmp(argv[1], "6521") == 0) {
    segread(&rs);

    r.x.ax = 0x6521;  /* 6521: capitalize string (length in CX) */
    r.x.cx = sizeof input;
    rs.ds = FP_SEG(buf);
    r.x.dx = FP_OFF(buf);
    intdosx(&r, &r, &rs);
    if (r.x.cflag != 0) {
      printf("FAIL: On capitalize string (AX=0x%04x)\n", r.x.ax);
      return 1;
    }

  } else if (strcmp(argv[1], "6522") == 0) {
    segread(&rs);

    r.x.ax = 0x6522;  /* 6522: capitalize ASCIZ string */
    r.x.cx = 0;
    rs.ds = FP_SEG(buf);
    r.x.dx = FP_OFF(buf);
    intdosx(&r, &r, &rs);
    if (r.x.cflag != 0) {
      printf("FAIL: On capitalize string (AX=0x%04x)\n", r.x.ax);
      return 1;
    }

  } else {
    printf("FAIL: Invalid argument '%s' != (6520|6521|6522)\n", argv[1]);
    return 1;
  }

  if (buf[sizeof input] != 0) {
    printf("FAIL: Byte after the string was modified (0x%02x)\n", buf[sizeof input]);
    return 1;
  }

  printf("INFO: result = '");
  for (i = 0; i < sizeof input; i++)
    printf("%02x", buf[i]);
  printf("'\n");

  return 0;
}
""".replace("@INPUT@", values))

    results = self.runDosemu("testit.bat", env=setup_country(self, info, lang))

    self.assertNotIn("FAIL:", results)

    m = re.search(r"INFO: result = '([0-9a-f]*)'", results)
    self.assertIsNotNone(m, results)
    self.assertEqual(bytes.fromhex(m.group(1)).decode(cp), otxt, results)


def get_country_yesno(self):

    # Finnish: kyllä / ei.
    yes, no = "Kk", "Ee"

    info, lang, cp = "358,850", "fi_FI", "cp850"

    # Yes, no, and lots of neither including Y/N, which must be rejected
    probe = "KkEe" + "YyNnJjSs" + "\x00 019AaMm@[{" + "äÄöÖåÅ"
    raw = probe.encode(cp)
    values = ", ".join("0x%02x" % b for b in raw)

    self.mkbat_testit("yesno")
    self.mkcom_with_ia16("yesno", r"""\
#include <dos.h>
#include <stdio.h>
#include <stdint.h>

static const uint8_t input[] = { @INPUT@ };

int main(void)
{
  union REGS r;
  unsigned i;

  printf("INFO: result = '");
  for (i = 0; i < sizeof input; i++) {
    r.x.ax = 0x6523;  /* yes/no character check */
    r.x.dx = input[i];
    intdos(&r, &r);
    if (r.x.cflag != 0) {
      printf("'\nFAIL: On check of 0x%02x (AX=0x%04x)\n", input[i], r.x.ax);
      return 1;
    }
    printf("%u", r.x.ax);
  }
  printf("'\n");

  return 0;
}
""".replace("@INPUT@", values))

    results = self.runDosemu("testit.bat", env=setup_country(self, info, lang))

    self.assertNotIn("FAIL:", results)

    m = re.search(r"INFO: result = '([0-9]*)'", results)
    self.assertIsNotNone(m, results)

    yes_b = {c.encode(cp)[0] for c in yes}
    no_b = {c.encode(cp)[0] for c in no}
    expected = "".join(
        "1" if b in yes_b else "0" if b in no_b else "2" for b in raw)

    self.assertEqual(m.group(1), expected, results)
