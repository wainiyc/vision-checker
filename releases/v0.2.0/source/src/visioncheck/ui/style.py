"""全局 QSS 样式：低饱和蓝绿主题。"""

PRIMARY_FROM = "#2FA98B"
PRIMARY_TO = "#4CC6A6"

QSS = """
* {
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", sans-serif;
    font-size: 13px;
    color: #1F3B37;
}

#Outer { background: transparent; }

QFrame#Root {
    background: #EDF4F2;
    border: 1px solid #D9EAE5;
    border-radius: 18px;
}
QFrame#Root[flat="true"] {
    border-radius: 0px;
    border: 0px;
}

#TitleBar { background: transparent; }
#AppTitle { font-size: 15px; font-weight: 600; color: #14453E; }
#AppSub { font-size: 11px; color: #7C9C98; }

QPushButton#WinBtn {
    background: transparent;
    border: none;
    border-radius: 7px;
    color: #5E827D;
    font-size: 15px;
    padding: 0px;
}
QPushButton#WinBtn:hover { background: #E0EDEA; color: #1F5F55; }
QPushButton#WinClose {
    background: transparent;
    border: none;
    border-radius: 7px;
    color: #5E827D;
    font-size: 15px;
    padding: 0px;
}
QPushButton#WinClose:hover { background: #F5C0C0; color: #8E2B2B; }

#Hero { font-size: 23px; font-weight: 600; color: #14453E; }
#HeroSub { font-size: 13px; color: #6E918C; }

QFrame#Card {
    background: #FFFFFF;
    border: 1px solid #DCEBE6;
    border-radius: 16px;
}
QLabel#CardTitle { font-size: 14px; font-weight: 600; color: #14453E; }
QLabel#BadgeRequired {
    background: #FDECEC;
    color: #C0392B;
    border-radius: 8px;
    padding: 2px 8px;
    font-size: 11px;
}
QLabel#BadgeOptional {
    background: #EFF3F2;
    color: #7C9C98;
    border-radius: 8px;
    padding: 2px 8px;
    font-size: 11px;
}
QLabel#FileName { font-size: 13px; font-weight: 500; color: #2A5A53; }
QLabel#FileNameEmpty { font-size: 13px; color: #A8BFBB; }
QLabel#FileHint { font-size: 12px; color: #8FA9A5; }

QPushButton#Ghost {
    background: #F1F8F6;
    border: 1px solid #CFE5DF;
    border-radius: 10px;
    color: #2E7D6E;
    padding: 7px 16px;
    font-size: 13px;
}
QPushButton#Ghost:hover { background: #E3F2ED; border-color: #9ED3C4; }
QPushButton#Ghost:pressed { background: #D6EDE6; }

QPushButton#Primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 #2FA98B, stop:1 #4CC6A6);
    color: #FFFFFF;
    border: none;
    border-radius: 24px;
    font-size: 16px;
    font-weight: 600;
}
QPushButton#Primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 #2B9C80, stop:1 #45BB9C);
}
QPushButton#Primary:pressed {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 #258A70, stop:1 #3FA98D);
}
QPushButton#Primary:disabled {
    background: #DCE9E5;
    color: #8FAAA5;
}

QProgressBar {
    border: none;
    background: #E2EFEB;
    border-radius: 5px;
    height: 10px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk {
    border-radius: 5px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #35B195, stop:1 #6BD7B8);
}

QComboBox {
    background: #F6FBFA;
    border: 1px solid #D6E8E3;
    border-radius: 10px;
    padding: 6px 12px;
    color: #23554D;
    min-height: 20px;
}
QComboBox:hover { border-color: #8FCDBD; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
    background: #FFFFFF;
    border: 1px solid #D6E8E3;
    selection-background-color: #DFF3ED;
    selection-color: #1F5F55;
    outline: none;
}

QLabel#ToggleHint { font-size: 11px; color: #8FA9A5; }
QLabel#Status { font-size: 12px; color: #7C9C98; }

QFrame#DialogCard {
    background: #FFFFFF;
    border-radius: 18px;
}
QLabel#DialogTitle { font-size: 19px; font-weight: 600; color: #14453E; }
QLabel#DialogSub { font-size: 12px; color: #7C9C98; }
QLabel#NoteText { font-size: 12px; color: #6E918C; }

QLineEdit {
    background: #F6FBFA;
    border: 1px solid #D6E8E3;
    border-radius: 10px;
    padding: 10px 12px;
    color: #1F3B37;
    font-size: 14px;
    selection-background-color: #CFEDE4;
}
QLineEdit:focus {
    border-color: #5FC4AA;
    background: #FFFFFF;
}
QLineEdit:disabled { background: #F0F4F3; color: #9FB5B1; }

QPushButton#Link {
    background: transparent;
    border: none;
    color: #2E8B7A;
    font-size: 12px;
    padding: 2px 4px;
}
QPushButton#Link:hover { color: #1C6355; }

QPushButton#Danger {
    background: #FDEDED;
    border: 1px solid #F3C9C9;
    border-radius: 10px;
    color: #B03A2E;
    padding: 6px 14px;
    font-size: 12px;
}
QPushButton#Danger:hover { background: #FADDDD; }
QPushButton#Danger:disabled {
    background: #F6F7F7;
    border-color: #E4E9E8;
    color: #B9C6C4;
}

QFrame#SchoolCard {
    background: #FFFFFF;
    border: 1px solid #DCEBE6;
    border-radius: 14px;
}
QLabel#SchoolName { font-size: 15px; font-weight: 600; color: #14453E; }
QLabel#SchoolMeta { font-size: 12px; color: #7C9C98; }

QScrollArea { background: transparent; border: none; }
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #C9DEDA;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: #A9CCC4; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

QLabel#RecoveryCode {
    font-size: 17px;
    font-weight: 600;
    color: #14453E;
    background: #F3FAF7;
    border: 1px dashed #9ED3C4;
    border-radius: 10px;
    padding: 14px 10px;
}
QLabel#ErrorText { font-size: 12px; color: #C0392B; }
QLabel#FieldLabel { font-size: 12px; color: #4A6B66; font-weight: 500; }

QCheckBox { font-size: 12px; color: #4A6B66; spacing: 8px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border: 1px solid #B9D4CD;
    border-radius: 4px;
    background: #FFFFFF;
}
QCheckBox::indicator:checked {
    background: #35B195;
    border-color: #35B195;
}
"""
