"""Sign the PlatformIO-generated ESP-IDF app image for the signed OTA build."""
from pathlib import Path
import subprocess

Import("env")  # noqa: F821  (SCons)


def sign(source, target, env):
    image = Path(str(target[0]))
    signed = image.with_suffix(".signed.bin")
    key = Path(env.subst("$PROJECT_DIR")) / "release-signing.pem"
    espsecure = Path(env.PioPlatform().get_package_dir("tool-esptoolpy")) / "espsecure.py"
    subprocess.run(
        [env.subst("$PYTHONEXE"), str(espsecure), "sign_data", "--version", "2",
         "--keyfile", str(key), "--output", str(signed), str(image)],
        check=True,
    )
    signed.replace(image)


firmware = "$BUILD_DIR/${PROGNAME}.bin"
env.Depends(firmware, "$PROJECT_DIR/release-signing.pem")  # noqa: F821
env.AddPostAction(firmware, sign)  # noqa: F821
