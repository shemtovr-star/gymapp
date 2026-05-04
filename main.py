import sys
from PySide6.QtWidgets import QApplication
from view import LoginWindow

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    login = LoginWindow()
    login.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()