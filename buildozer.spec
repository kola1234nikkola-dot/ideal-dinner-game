[app]
android.accept_sdk_license = True
android.ndk = 25b
android.minapi = 21
android.api = 33
android.build_tools = 34.0.0
title = Операция Идеальный ужин
package.name = idealdinner
package.domain = org.kolya
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,txt,mp3,wav,ogg,json,ttf
version = 1.0
requirements = python3,kivy
orientation = portrait
fullscreen = 0
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = True

[buildozer]
log_level = 2
warn_on_root = 1

p4a.branch = release-2024.01.21
