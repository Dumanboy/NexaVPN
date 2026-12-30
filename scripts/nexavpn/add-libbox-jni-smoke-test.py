#!/usr/bin/env python3
"""Install an Android instrumentation smoke test for the isolated libbox JNI runtime."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: add-libbox-jni-smoke-test.py BUILD_DIR/bridge-integration")

root = Path(sys.argv[1]).resolve()
gradle = root / "build.gradle"
if not gradle.is_file():
    raise SystemExit(f"missing Android library module: {gradle}")

text = gradle.read_text(encoding="utf-8")
for dependency in (
    "androidTestImplementation 'androidx.test:core:1.6.1'",
    "androidTestImplementation 'androidx.test:runner:1.6.2'",
    "androidTestImplementation 'androidx.test.ext:junit:1.2.1'",
):
    if dependency not in text:
        raise SystemExit(f"instrumentation dependency missing from bridge-integration/build.gradle: {dependency}")

test_dir = root / "src/androidTest/java/io/github/m4hdisa/bridge"
test_dir.mkdir(parents=True, exist_ok=True)
test_file = test_dir / "LibboxJniSmokeTest.java"
test_file.write_text(r'''package io.github.m4hdisa.bridge;

import android.content.Context;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.junit.Test;
import org.junit.runner.RunWith;

import static org.junit.Assert.assertNotNull;

/**
 * Forces the actual Android class loader to initialize gomobile's bg.Seq.
 * This executes System.loadLibrary("box") and the native bg.Seq.init() call.
 * A mere ELF symbol listing or successful APK packaging cannot replace this test.
 */
@RunWith(AndroidJUnit4.class)
public final class LibboxJniSmokeTest {
    @Test
    public void isolatedLibboxRuntimeInitializesOnDevice() throws Exception {
        Context target = InstrumentationRegistry.getInstrumentation().getTargetContext();
        Class<?> seq = Class.forName("bg.Seq", true, target.getClassLoader());
        assertNotNull(seq);
        assertNotNull(seq.getDeclaredMethod("touch"));
        seq.getMethod("touch").invoke(null);
    }
}
''', encoding="utf-8")
print(f"ANDROID_JNI_SMOKE_TEST_INSTALLED: {test_file}")
