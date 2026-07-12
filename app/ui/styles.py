APP_STYLE = r"""
* {
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 10.5pt;
    color: #e8eaf0;
}
QMainWindow, QWidget {
    background: #0e1016;
}
QFrame#Sidebar {
    background: #12151d;
    border-right: 1px solid #252a36;
}
QLabel#Brand {
    font-size: 18pt;
    font-weight: 700;
    color: #ffffff;
}
QLabel#BrandSub, QLabel#Muted, QLabel#Hint {
    color: #858c9e;
}
QLabel#PageTitle {
    font-size: 21pt;
    font-weight: 700;
    color: #ffffff;
}
QLabel#PageDescription {
    color: #8d94a6;
    font-size: 10pt;
}
QFrame#Card {
    background: #171a22;
    border: 1px solid #272c38;
    border-radius: 14px;
}
QFrame#ProfileCard {
    background: #151821;
    border: 1px solid #292f3d;
    border-radius: 14px;
}
QLabel#CardTitle {
    font-size: 12pt;
    font-weight: 650;
    color: #ffffff;
}
QLabel#BigName {
    font-size: 16pt;
    font-weight: 700;
    color: #ffffff;
}
QLabel#Value {
    color: #d8dbe5;
}
QLabel#Accent {
    color: #9b87ff;
    font-weight: 600;
}
QPushButton {
    min-height: 38px;
    padding: 0 16px;
    background: #242936;
    border: 1px solid #333a4a;
    border-radius: 9px;
    color: #f2f3f7;
    font-weight: 600;
}
QPushButton:hover {
    background: #2b3140;
    border-color: #454d61;
}
QPushButton:pressed {
    background: #202530;
}
QPushButton#PrimaryButton {
    background: #7157e8;
    border-color: #826cff;
    color: white;
}
QPushButton#PrimaryButton:hover {
    background: #7b63eb;
}
QPushButton#DangerButton {
    background: #3a2329;
    border-color: #68404a;
    color: #ffb8c3;
}
QPushButton#NavButton {
    min-height: 44px;
    text-align: left;
    padding-left: 16px;
    background: transparent;
    border: 0;
    color: #9aa1b2;
}
QPushButton#NavButton:hover {
    background: #1a1e28;
    color: #ffffff;
}
QPushButton#NavButton:checked {
    background: #24213a;
    color: #b9aaff;
    border-left: 3px solid #8f76ff;
    border-radius: 7px;
}
QLineEdit, QComboBox {
    min-height: 40px;
    padding: 0 12px;
    background: #10131a;
    border: 1px solid #303645;
    border-radius: 9px;
    selection-background-color: #7157e8;
}
QLineEdit:focus, QComboBox:focus {
    border: 1px solid #7e68ee;
}
QComboBox::drop-down {
    border: 0;
    width: 28px;
}
QComboBox QAbstractItemView {
    background: #171a22;
    border: 1px solid #343b4b;
    selection-background-color: #302b52;
}
QCheckBox {
    spacing: 9px;
    color: #cdd1dc;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid #454d60;
    background: #11141b;
}
QCheckBox::indicator:checked {
    background: #765ee9;
    border-color: #947eff;
}
QScrollArea {
    border: 0;
}
QStatusBar {
    background: #12151d;
    color: #8f96a8;
}
QToolTip {
    background: #252a36;
    color: #ffffff;
    border: 1px solid #3b4353;
}
"""
