"""Manter uma janela de verdade na faixa "sempre no topo" do Windows.

A bolinha (e o aviso preso nela) reafirmavam o topo chamando
SetWindowPos pelo ctypes.windll cru, sem dizer os tipos. Sem argtypes o
ctypes passa o HWND_TOPMOST (-1) como int de 32 bits, e o HWND e
ponteiro de 64: o Windows recebia um handle que nao existe e recusava
com erro 1400 -- toda vez, calado (o retorno nunca era olhado). Ou
seja, a reafirmacao a cada 3s e a do gancho de troca de janela nunca
fizeram nada; a bolinha so ficava no topo pelo WindowStaysOnTopHint do
Qt, aplicado uma vez ao abrir.

Quando alguma coisa tira ela dali, ela fica marcada como topmost mas
enfiada no meio das janelas comuns (visto na maquina em 02/12: debaixo
do VS Code, Chrome, Parsec, WhatsApp). Dai o Win+D traz a area de
trabalho pra frente das janelas comuns -- e cobre a bolinha junto,
parecendo que ela fechou.
"""
import ctypes
from ctypes import wintypes

HWND_TOPMOST = wintypes.HWND(-1)
HWND_NOTOPMOST = wintypes.HWND(-2)
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
_FLAGS = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE

GW_HWNDPREV = 3
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x0008
DWMWA_CLOAKED = 14

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_dwmapi = ctypes.WinDLL("dwmapi")

_SetWindowPos = _user32.SetWindowPos
_SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                          ctypes.c_int, ctypes.c_int, ctypes.c_uint]
_SetWindowPos.restype = wintypes.BOOL
_GetWindow = _user32.GetWindow
_GetWindow.argtypes = [wintypes.HWND, ctypes.c_uint]
_GetWindow.restype = wintypes.HWND
_IsWindowVisible = _user32.IsWindowVisible
_IsWindowVisible.argtypes = [wintypes.HWND]
_IsWindowVisible.restype = wintypes.BOOL
_GetWindowLongW = _user32.GetWindowLongW
_GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
_GetWindowLongW.restype = wintypes.LONG
_GetClassNameW = _user32.GetClassNameW
_GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_GetClassNameW.restype = ctypes.c_int
_DwmGetWindowAttribute = _dwmapi.DwmGetWindowAttribute
_DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
_DwmGetWindowAttribute.restype = ctypes.c_long


def _cloaked(hwnd):
    # janela "visivel" mas escondida pelo DWM (app de outra area de
    # trabalho virtual, menu Iniciar fechado): nao cobre nada
    value = wintypes.DWORD(0)
    if _DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(value), ctypes.sizeof(value)) != 0:
        return False
    return bool(value.value)


def buried_under(hwnd):
    """Classe da primeira janela COMUM (nao topmost) que esta acima dessa
    na pilha do Windows, ou None se ela esta na faixa do topo como devia."""
    above = _GetWindow(hwnd, GW_HWNDPREV)
    steps = 0
    while above and steps < 2000:
        steps += 1
        if (_IsWindowVisible(above)
                and not (_GetWindowLongW(above, GWL_EXSTYLE) & WS_EX_TOPMOST)
                and not _cloaked(above)):
            name = ctypes.create_unicode_buffer(128)
            _GetClassNameW(above, name, 128)
            return name.value or "?"
        above = _GetWindow(above, GW_HWNDPREV)
    return None


def reassert(hwnd):
    """Poe a janela no topo da faixa "sempre no topo", sem ativar nem
    mover. Devolve (classe_que_estava_por_cima_ou_None, erro_ou_None)."""
    buried = buried_under(hwnd)
    error = None
    if not _SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, _FLAGS):
        error = ctypes.get_last_error()
    if buried and buried_under(hwnd):
        # se o Windows ja acha que ela e topmost e mesmo assim nao
        # reordenou: tira da faixa e poe de volta
        _SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, _FLAGS)
        if not _SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, _FLAGS):
            error = ctypes.get_last_error()
    return buried, error
