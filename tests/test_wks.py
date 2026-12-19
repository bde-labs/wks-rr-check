import io
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from wks_rr_check.cli import main, read_file
from tree_check import check_tree

USAGE = "usage: wks-rr-check <file>\n"


def run(args, opener):
    out, err = io.StringIO(), io.StringIO()
    code = main(args, opener=opener, stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


def bytes_run(data):
    return run(["input"], lambda path: data)


def expected(text):
    if text.startswith("wks "):
        return 0, text + "\n", ""
    return 1, "", "error " + text + "\n"


class CheckerTests(unittest.TestCase):
    def test_help_h(self):
        self.assertEqual(run(["-h"], None), (0, USAGE, ""))

    def test_help_long(self):
        self.assertEqual(run(["--help"], None), (0, USAGE, ""))

    def test_help_columns(self):
        for columns in ("20", "80"):
            result = subprocess.run([sys.executable, "-B", "-m", "wks_rr_check", "--help"], env={"COLUMNS": columns}, capture_output=True, text=True)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, USAGE, ""))

    def test_usage_no_args(self):
        self.assertEqual(run([], None), (2, "", USAGE))

    def test_usage_extra_arg(self):
        def fail(path):
            self.fail("opened a path")
        self.assertEqual(run(["one", "two"], fail), (2, "", USAGE))

    def test_usage_unknown_flag(self):
        self.assertEqual(run(["--nope"], None), (2, "", USAGE))

    def test_usage_newline_flag(self):
        self.assertEqual(run(["--foo\nbar"], None), (2, "", USAGE))

    def test_usage_dash_path(self):
        self.assertEqual(run(["-samples"], None), (2, "", USAGE))

    def test_newline_path_is_opened(self):
        def missing(path):
            self.assertEqual(path, "foo\nbar")
            raise OSError()
        self.assertEqual(run(["foo\nbar"], missing), expected("unreadable"))

    def test_missing_file(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["missing-file"], stdout=out, stderr=err), 1)
        self.assertEqual((out.getvalue(), err.getvalue()), ("", "error unreadable\n"))

    def test_directory(self):
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(["."], stdout=out, stderr=err), 1)
        self.assertEqual((out.getvalue(), err.getvalue()), ("", "error unreadable\n"))
        def bad_open(path):
            raise OSError()
        self.assertEqual(run(["."], bad_open), expected("unreadable"))

    def subprocess_sample(self, module, path, result):
        proc = subprocess.run([sys.executable, "-B", "-m", module, path], capture_output=True, text=True)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr), expected(result))

    def test_clean_sample_file(self):
        self.subprocess_sample("wks_rr_check", "samples/clean.txt", "wks 10.0.0.51 6 25")

    def test_failing_sample_file(self):
        self.subprocess_sample("wks_rr_check", "samples/failing.txt", "bad-port")

    def test_module_cli(self):
        self.subprocess_sample("wks_rr_check.cli", "samples/clean.txt", "wks 10.0.0.51 6 25")

    def test_pass_stderr_empty(self):
        self.assertEqual(bytes_run(b"10.0.0.51 TCP 25"), expected("wks 10.0.0.51 6 25"))

    def test_same_bytes_twice(self):
        data = b"10.0.0.51 TCP 25"
        result = expected("wks 10.0.0.51 6 25")
        self.assertEqual(bytes_run(data), result)
        self.assertEqual(bytes_run(data), result)

    def test_too_large(self):
        self.assertEqual(bytes_run(b"A" * 4097), expected("too-large"))
        self.assertEqual(read_file("input", lambda path: b"data"), b"data")

        def raise_oserror(path):
            raise OSError()

        with self.assertRaises(OSError):
            read_file("input", raise_oserror)

        class Info:
            def __init__(self, size):
                self.st_size = size
                self.st_mode = 0o100644

        prefix = b"10.0.0.51 TCP".ljust(4096, b" ")
        with patch.object(os, "open", return_value=123), \
             patch.object(os, "fstat", return_value=Info(4097)), \
             patch.object(os, "read") as read, \
             patch.object(os, "close"):
            out, err = io.StringIO(), io.StringIO()
            code = main(["input"], stdout=out, stderr=err)
            self.assertEqual((code, out.getvalue(), err.getvalue()), expected("too-large"))
            read.assert_not_called()

        with patch.object(os, "open", return_value=123), \
             patch.object(os, "fstat", return_value=Info(4096)), \
             patch.object(os, "read", side_effect=[prefix[:10], prefix[10:]]) as read, \
             patch.object(os, "close"):
            out, err = io.StringIO(), io.StringIO()
            code = main(["input"], stdout=out, stderr=err)
            self.assertEqual((code, out.getvalue(), err.getvalue()), expected("wks 10.0.0.51 6"))
            self.assertEqual([call.args for call in read.call_args_list], [(123, 4096), (123, 4086)])

    def tree(self, kind):
        class Entry:
            name = ".git"
            path = "root/.git"
            def is_symlink(self):
                return kind == "link"
            def is_dir(self, follow_symlinks=False):
                return kind == "directory"
        def scan(path):
            if path != "root":
                self.fail("descended into .git")
            return [Entry()]
        return check_tree("root", scan, lambda path: b"\0")

    def test_skip_root_git_dir(self):
        self.assertTrue(self.tree("directory"))

    def test_git_symlink_fails(self):
        self.assertFalse(self.tree("link"))

    def test_git_file_nul_fails(self):
        self.assertFalse(self.tree("file"))


CASES = {
    "cap_one_token": (b"A" * 4096, "bad-shape"),
    "empty": (b"", "bad-shape"),
    "only_lf": (b"\n", "bad-shape"),
    "only_spaces": (b"   ", "bad-shape"),
    "one_token": (b"10.0.0.51", "bad-shape"),
    "two_lfs": (b"10.0.0.51 TCP\n\n", "bad-shape"),
    "crlf": (b"10.0.0.51 TCP\r\n", "bad-shape"),
    "paren": (b"(10.0.0.51 TCP)", "bad-shape"),
    "comma": (b"10.0.0.51, TCP", "bad-shape"),
    "semicolon": (b"10.0.0.51 TCP ; 25", "bad-shape"),
    "quote": (b'"10.0.0.51" TCP', "bad-shape"),
    "backslash": (b"10.0.0.51 TCP \\25", "bad-shape"),
    "vertical_tab": (b"10.0.0.51\vTCP", "bad-shape"),
    "high_byte": (bytes([128]), "bad-shape"),
    "fullwidth_digit": ("10.0.0.51 TCP １".encode(), "bad-shape"),
    "wks_upper": (b"WKS 10.0.0.51 TCP 25", "bad-type"),
    "wks_lower": (b"wks 10.0.0.51 TCP 25", "bad-type"),
    "wks_mixed": (b"Wks 10.0.0.51 TCP 25", "bad-type"),
    "wks_before_bad_address": (b"WKS 010.2.0.52 TCP", "bad-type"),
    "shape_before_type": (b"(WKS 10.0.0.51 TCP)", "bad-shape"),
    "clean_tcp": (b"10.0.0.51 TCP 25\n", "wks 10.0.0.51 6 25"),
    "no_trailing_lf": (b"10.0.0.51 TCP 25", "wks 10.0.0.51 6 25"),
    "tab_separator": (b"10.0.0.51\tTCP\t25", "wks 10.0.0.51 6 25"),
    "leading_space": (b"  10.0.0.51 TCP 25", "wks 10.0.0.51 6 25"),
    "udp_no_ports": (b"10.2.0.52 UDP", "wks 10.2.0.52 17"),
    "decimal_protocol": (b"10.0.0.51 6 25", "wks 10.0.0.51 6 25"),
    "protocol_zero": (b"10.0.0.51 0", "wks 10.0.0.51 0"),
    "protocol_255": (b"0.0.0.0 255", "wks 0.0.0.0 255"),
    "tcp_lower": (b"10.0.0.51 tcp 25", "wks 10.0.0.51 6 25"),
    "tcp_mixed": (b"10.0.0.51 Tcp 25", "wks 10.0.0.51 6 25"),
    "udp_mixed": (b"10.0.0.51 uDp", "wks 10.0.0.51 17"),
    "port_zero": (b"10.0.0.51 TCP 0", "wks 10.0.0.51 6 0"),
    "port_255": (b"10.0.0.51 TCP 255", "wks 10.0.0.51 6 255"),
    "repeat_ports": (b"10.0.0.51 TCP 25 25", "wks 10.0.0.51 6 25 25"),
    "port_order": (b"10.0.0.51 TCP 1 3 2", "wks 10.0.0.51 6 1 3 2"),
    "rfc_address_example": (b"192.0.5.6 TCP", "wks 192.0.5.6 6"),
    "single_zero_group": (b"10.0.0.0 UDP", "wks 10.0.0.0 17"),
    "leading_zero_address": (b"010.2.0.52 TCP", "bad-address"),
    "leading_zero_last": (b"10.2.0.052 TCP", "bad-address"),
    "double_zero_group": (b"10.00.0.1 TCP", "bad-address"),
    "group_256": (b"10.2.0.256 TCP", "bad-address"),
    "four_digits_before_int": (b"1000.0.0.1 TCP", "bad-address"),
    "three_groups": (b"10.2.0 TCP", "bad-address"),
    "five_groups": (b"10.2.0.52.1 TCP", "bad-address"),
    "empty_group": (b"10..0.1 TCP", "bad-address"),
    "letter_group": (b"10.a.0.1 TCP", "bad-address"),
    "owner_word": (b"TCP 10.0.0.51 25", "bad-address"),
    "dotted_wks": (b"WKS.10.0.1 TCP", "bad-address"),
    "protocol_06": (b"10.0.0.51 06", "bad-protocol"),
    "protocol_065": (b"10.0.0.51 065", "bad-protocol"),
    "protocol_256": (b"10.0.0.51 256", "bad-protocol"),
    "protocol_four_digits": (b"10.0.0.51 0006", "bad-protocol"),
    "protocol_icmp": (b"10.0.0.51 ICMP", "bad-protocol"),
    "protocol_in": (b"10.0.0.51 IN 25", "bad-protocol"),
    "protocol_mixed": (b"10.0.0.51 TCP6", "bad-protocol"),
    "protocol_400_digits": (b"1.2.3.4 " + b"9" * 400 + b" 1", "bad-protocol"),
    "address_wins": (b"010.2.0.52 ICMP", "bad-address"),
    "protocol_wins": (b"10.0.0.51 ICMP TELNET", "bad-protocol"),
    "failing_sample_bytes": (b"10.0.0.51 TCP TELNET FTP SMTP\n", "bad-port"),
    "port_256": (b"10.0.0.51 TCP 256", "bad-port"),
    "port_025": (b"10.0.0.51 TCP 025", "bad-port"),
    "port_after_good": (b"10.0.0.51 TCP 25 TELNET", "bad-port"),
    "trailing_separator": (b"10.0.0.51 TCP 25 ", "wks 10.0.0.51 6 25"),
    "double_space": (b"10.0.0.51  TCP  25", "wks 10.0.0.51 6 25"),
    "udp_port_25": (b"10.0.0.51 UDP 25", "wks 10.0.0.51 17 25"),
}


def make_test(data, result):
    def test(self):
        self.assertEqual(bytes_run(data), expected(result))
    return test


for name, (data, result) in CASES.items():
    setattr(CheckerTests, "test_" + name, make_test(data, result))
