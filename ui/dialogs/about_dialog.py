# -*- coding: utf-8 -*-
"""关于对话框"""

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
)


class AboutDialog(QDialog):
    # ↓↓↓ 在这里填写你自己的信息 ↓↓↓
    GITHUB_URL = "https://github.com/Reb312"
    GITHUB_TEXT = "GitHub · Reb312"
    EMAIL = ""  # 填写邮箱后自动显示；留空则不展示邮箱行

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("关于")
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        title = QLabel("Converter-QT5")
        title.setAlignment(Qt.AlignCenter)
        f = QFont()
        f.setPointSize(18)
        f.setBold(True)
        title.setFont(f)
        layout.addWidget(title)

        subtitle = QLabel("基于 PyQt5 + FFmpeg 工具")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #666;")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        layout.addSpacing(16)

        desc = QLabel(
            "支持图片 / 音频 / 视频批量转换、GIF 生成、\n"
            "音频提取、混流、批量重命名、元数据编辑等。"
        )
        desc.setAlignment(Qt.AlignCenter)
        layout.addWidget(desc)

        layout.addSpacing(24)

        contact = QLabel("联系")
        contact.setAlignment(Qt.AlignCenter)
        contact.setStyleSheet("color: #888; font-weight: bold;")
        layout.addWidget(contact)

        github_line = QLabel(
            f'GitHub: <a href="{self.GITHUB_URL}">{self.GITHUB_TEXT}</a>'
        )
        github_line.setAlignment(Qt.AlignCenter)
        github_line.setOpenExternalLinks(True)
        github_line.setTextInteractionFlags(Qt.TextBrowserInteraction)
        layout.addWidget(github_line)

        if self.EMAIL and '@' in self.EMAIL:
            email_line = QLabel(
                f'邮箱: <a href="mailto:{self.EMAIL}">{self.EMAIL}</a>'
            )
            email_line.setAlignment(Qt.AlignCenter)
            email_line.setOpenExternalLinks(True)
            email_line.setTextInteractionFlags(Qt.TextBrowserInteraction)
            layout.addWidget(email_line)

        layout.addSpacing(20)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.setFixedWidth(100)
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
