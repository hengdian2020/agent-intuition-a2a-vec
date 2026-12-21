"""Include pinned support files when building wheels without shadowing in-tree tests."""
from hashlib import sha256
from pathlib import Path
from setuptools import setup
from setuptools.command.build_py import build_py

RESOURCES = (
    ("RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv",
     "hard_rule/ASSERTION_INDEX.tsv",
     "c8b6173307cc2b7e759741fd0ff2a76d41ce2be7443dd07758462c5d6084ddbc"),
    ("a2a_vec_v1_0_2_final.md", "resources/a2a_vec_v1_0_2_final.md",
     "68094285a1e5071955e4acff5884774e165a9a1cd6743a70b263bc4642797f76"),
)


class IncludePinnedInputs(build_py):
    def run(self):
        super().run()
        for source, relative, pin in RESOURCES:
            content = Path(source).read_bytes()
            if sha256(content).hexdigest() != pin:
                raise RuntimeError("Pinned resource changed " + source)
            destination = Path(self.build_lib) / "a2a_vec" / relative
            destination.parent.mkdir(exist_ok=True, parents=True)
            destination.write_bytes(content)


setup(cmdclass={"build_py": IncludePinnedInputs})
