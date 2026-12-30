import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

lock = module("validate_runtime_lock")
smoke = module("container_smoke")

class SecurityCITests(unittest.TestCase):
    def test_accept_complete_pins(self):
        self.assertEqual(len(lock.validate("mcp==1.29.0\nPyYAML==6.0.3\nanyio==4.9.0\n")),3)
    def test_reject_partial_lock(self):
        with self.assertRaises(ValueError):
            lock.validate("mcp==1.29.0")
    def test_reject_direct_reference(self):
        with self.assertRaises(ValueError):
            lock.validate("mcp @ https://example.invalid/pkg")
    def test_reject_duplicate_normalized_names(self):
        with self.assertRaises(ValueError):
            lock.validate("pyyaml==6.0.3\nPyYAML==6.0.2")
    def test_accept_restricted_profile(self):
        smoke.verify(65532,True,["lo"],"0000000000000000","1")
    def test_reject_unrestricted_profiles(self):
        for args in [(0,True,["lo"],"0","1"),(65532,False,["lo"],"0","1"),
                     (65532,True,["lo","eth0"],"0","1"),(65532,True,["lo"],"1","1"),
                     (65532,True,["lo"],"0","0")]:
            with self.subTest(args=args),self.assertRaises(RuntimeError):
                smoke.verify(*args)
