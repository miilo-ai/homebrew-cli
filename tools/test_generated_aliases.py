"""Exercise cargo-dist alias preparation across Homebrew's four native targets."""
import json
import subprocess
import unittest
from prepare_formula import inline_generated_alias_helpers

GENERATED = '''class Package
  BINARY_ALIASES = {
    "aarch64-apple-darwin": { "miilo": ["mylo"] },
    "x86_64-apple-darwin": { "miilo-local": ["local-mac"] },
    "aarch64-unknown-linux-gnu": { "miilo": ["linux-arm"] },
    "x86_64-unknown-linux-gnu": { "miilo-local": ["local-linux"] },
  }.freeze
  def target_triple
    cpu = Hardware::CPU.arm? ? "aarch64" : "x86_64"
    os = OS.mac? ? "apple-darwin" : "unknown-linux-gnu"

    "#{cpu}-#{os}"
  end
  def install_binary_aliases!
    BINARY_ALIASES[target_triple.to_sym].each do |source, dests|
      dests.each do |dest|
        bin.install_symlink bin/source.to_s => dest
      end
    end
  end
  def install
    install_binary_aliases!
  end
  def bin
    @bin ||= FakeBin.new
  end
end
'''
HARNESS = '''require "json"
module Hardware
  module CPU
    def self.arm?; ENV.fetch("ARM") == "true"; end
  end
end
module OS
  def self.mac?; ENV.fetch("MAC") == "true"; end
end
class FakeBin
  attr_reader :links
  def initialize; @links = []; end
  def /(value); "/fixture/bin/#{value}"; end
  def install_symlink(value); @links << value; end
end
'''


class GeneratedAliases(unittest.TestCase):
    def test_aliases_are_preserved_for_every_native_target(self):
        import os
        prepared = inline_generated_alias_helpers(GENERATED)
        self.assertNotIn('def target_triple', prepared)
        self.assertNotIn('def install_binary_aliases!', prepared)
        for arm, mac, source, name in [
            (True, True, 'miilo', 'mylo'),
            (False, True, 'miilo-local', 'local-mac'),
            (True, False, 'miilo', 'linux-arm'),
            (False, False, 'miilo-local', 'local-linux'),
        ]:
            with self.subTest(arm=arm, mac=mac):
                env = dict(os.environ, ARM=str(arm).lower(), MAC=str(mac).lower())
                results = []
                for code in [GENERATED, prepared]:
                    result = subprocess.run(['ruby', '-e', HARNESS + code + '\np = Package.new; p.install; puts JSON.generate(p.bin.links)'], env=env, text=True, capture_output=True, check=True, timeout=10)
                    results.append(json.loads(result.stdout))
                self.assertEqual(results[0], results[1])
                self.assertEqual(results[1], [{'/fixture/bin/' + source: name}])
        self.assertEqual(inline_generated_alias_helpers(prepared), prepared)

    def test_unknown_or_partial_generated_helpers_fail_closed(self):
        for source in [GENERATED.replace('"aarch64" : "x86_64"', '"other" : "x86_64"'), GENERATED.replace('    install_binary_aliases!\n', '')]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                inline_generated_alias_helpers(source)
