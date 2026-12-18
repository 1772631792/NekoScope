"""应用设置：统一用 NekoScope 作为组织名，并从旧版 Monitor 迁移一次。"""

from __future__ import annotations

from PySide6.QtCore import QSettings

APP_ORG = "NekoScope"
APP_NAME = "PacketMonitor"
LEGACY_ORG = "Monitor"

# 字号范围单点定义：设置界面、加载与显示共用，避免三方悄悄分叉。
HEX_FONT_MIN, HEX_FONT_MAX, HEX_FONT_DEFAULT = 12, 22, 14
TABLE_FONT_MIN, TABLE_FONT_MAX, TABLE_FONT_DEFAULT = 12, 18, 14

# 请求 / 响应超时阈值，设置界面与启动时加载共用。
TIMEOUT_MIN_MS, TIMEOUT_MAX_MS, TIMEOUT_DEFAULT_MS = 50, 60000, 600


def app_settings() -> QSettings:
    settings = QSettings(APP_ORG, APP_NAME)
    # 用独立标记而非“是否为空”判断：用户只要存过任意一项新设置，旧逻辑就永不迁移。
    if not settings.value("migrated_from_legacy", False, type=bool):
        legacy = QSettings(LEGACY_ORG, APP_NAME)
        keys = legacy.allKeys()
        if keys:
            for key in keys:
                if key == "migrated_from_legacy":
                    continue
                if not settings.contains(key):  # 不覆盖用户已改过的新设置
                    settings.setValue(key, legacy.value(key))
        settings.setValue("migrated_from_legacy", True)
        settings.sync()
    return settings
