import os
import sys
import webbrowser
from threading import Timer
from pathlib import Path
import streamlit.web.cli as stcli

def main():
    root = Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))
    os.chdir(root)
    timer=Timer(1.5,lambda:webbrowser.open_new("http://localhost:8501"))
    timer.daemon=True
    timer.start()
    sys.argv=["streamlit","run",str(root/"marpol.py"),"--global.developmentMode=false",
              "--server.headless=true","--server.address=127.0.0.1","--browser.gatherUsageStats=false"]
    sys.exit(stcli.main())

if __name__=="__main__":
    main()
