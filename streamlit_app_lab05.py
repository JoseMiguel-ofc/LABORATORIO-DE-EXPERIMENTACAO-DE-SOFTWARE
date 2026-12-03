"""Ponto de entrada do dashboard do Lab05 no Streamlit Cloud.

Mesmo motivo do streamlit_app.py do Lab04: o espaço em "LABORATORIO 05" quebra a
instalação do requirements.txt, então o app é publicado a partir da raiz, com o
requirements.txt daqui. Localmente: "python -m streamlit run dashboard/app.py"
dentro de LABORATORIO 05.
"""
import runpy
import sys
from pathlib import Path

LAB05 = Path(__file__).resolve().parent / "LABORATORIO 05"
if str(LAB05) not in sys.path:
    sys.path.insert(0, str(LAB05))
runpy.run_path(str(LAB05 / "dashboard" / "app.py"), run_name="__main__")
