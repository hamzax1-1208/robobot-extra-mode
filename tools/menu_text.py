"""Texts for the two questions in the menu, added to msg/<language>/TitleMenu.msbt:
Story / Extra, and the language (behind the options button that used to lead to the closed Nintendo eShop). build() ->
{relative path: bytes}"""

import glob
import os

import msbt
import paths
from menu_script import LANGTEXTS, TEXTS

O = os.path.join(paths.ORIGINAL, "msg")
C, E = "\x0e\x00\x03\x04\u4bff\uff32", "\x0e\x00\x03\x04\x00\uff00"  # the game's own orange / back to black
BTN = "OptionShopBtnText"
SIZE = lambda n: "\x0e\x00\x02\x02" + chr(n)
# question, the two buttons; behind the word the program puts how much of the file is done (button())
T = {
    "English": ("Which story will you play?\n{Extra Mode} has tougher foes\nand its own save data.", "Story", "Extra"),
    "French": ("Quelle aventure choisir ?\nLe {mode Extra} est plus dur\net a sa propre sauvegarde.", "Histoire", "Extra"),
    "German": ("Welche Story spielst du?\nDer {Extra-Modus} ist schwerer\nund hat eigene Speicherdaten.", "Story", "Extra"),
    "Italian": ("Quale storia vuoi giocare?\nLa {modalità Extra} è più dura\ne ha un salvataggio separato.", "Storia", "Extra"),
    "Spanish": ("¿Qué historia quieres jugar?\nEl {modo Extra} es más difícil\ny tiene su propia partida.", "Historia", "Extra"),
    "Japanese": (
        "どちらの モードで あそびますか？\n{エクストラ}は てきが つよくなり、\nセーブデータも べつに なります。",
        "ストーリー",
        "エクストラ",
    ),
    "Turkish": ("Hangi hikâyeyi oynarsın?\n{Ekstra Mod}: daha güçlü\nrakipler ve ayrı bir kayıt.", "Hikâye", "Ekstra"),
}
# question, this language, the other one, options button
LANG = {
    "English": ("Play in which {language}?\nThe game goes back to\nthe title screen.", "English", "Türkçe", "Language / Dil"),
    "French": ("Quelle {langue} choisir ?\nLe jeu revient à\nl'écran titre.", "Français", "Türkçe", "Langue / Dil"),
    "German": ("In welcher {Sprache} spielen?\nDas Spiel kehrt zum\nTitelbildschirm zurück.", "Deutsch", "Türkçe", "Sprache / Dil"),
    "Italian": ("In quale {lingua} vuoi giocare?\nIl gioco tornerà alla\nschermata del titolo.", "Italiano", "Türkçe", "Lingua / Dil"),
    "Spanish": ("¿En qué {idioma} quieres jugar?\nEl juego volverá a la\npantalla de título.", "Español", "Türkçe", "Idioma / Dil"),
    "Japanese": ("どの {ことば}で あそびますか？\nタイトルに もどります。", "にほんご", "Türkçe", "ことば / Dil"),
    "Turkish": ("Hangi {dilde} oynamak istersin?\nOyun başlık ekranına döner.", "Türkçe", "English", "Dil / Language"),
}
ROOM = 95
SMALL = 62  # width of the text field on the buttons is 96; size of the percentage


def button(lang):
    """the two button texts: word in one size (as large as fits with 100 %), then the percentage (# = 0..100) smaller"""
    import boxes

    w = lambda t: boxes.width(t, "CommonStd_OL.bcfnt", 21.0, -1.0)
    num = " %#" if lang == "Turkish" else " #%"
    W = T[lang][1:3]
    k = min(100, int((ROOM - w(num.replace("#", "100")) * SMALL / 100) / max(map(w, W)) * 100))
    assert k >= 60, (lang, k)
    r = tuple(SIZE(k) + x + SIZE(SMALL) + num + SIZE(100) for x in W)
    assert all(len(x) + 3 <= 32 for x in r)
    return r  # the program has room for 32 letters: "100" instead of "#", and the end


def one(old, lang):
    """the texts of both questions into one TitleMenu file"""
    r = msbt.parse(old)
    o = msbt.parse(old)
    q = LANG[lang]
    t = T[lang]
    new = dict(zip(TEXTS, (t[0],) + button(lang)))
    new.update(zip(LANGTEXTS, q))
    new = {k: x.replace("{", C).replace("}", E) for k, x in new.items()}
    for k, x in new.items():
        msbt.add(r, k, x, "MetaGoOpenText")
    btn = SIZE(85) + q[3] + SIZE(100)
    r["text"][msbt.labels(r)[BTN]] = (btn + "\0").encode("utf-16le")
    b = msbt.build(r)
    n = msbt.parse(b)
    assert (
        msbt.build(n) == b
        and all(msbt.text(n, k) == msbt.text(o, k) for k in msbt.labels(o) if k != BTN)
        and msbt.text(n, BTN) == btn + "\0"
        and all(msbt.text(n, k) == x + "\0" for k, x in new.items())
    )
    return b


def build(verbose=False):
    import turkish

    out = {}
    W = turkish.Width()
    font = W.f.cmap
    for g in T:
        for x in (T[g][0], LANG[g][0]):
            w = max(W.lines(x.replace("{", "").replace("}", "")))
            assert w <= 232, (g, x, w)  # the longest line of the game's own questions here; at about 258 it breaks
        assert max(W.lines(LANG[g][3])) * 0.85 <= 97, g  # official button texts: up to 97
    for d in sorted(glob.glob(O + "/*_*")):
        l = os.path.basename(d)
        g = l.split("_")[1]
        miss = {c for x in T[g] + LANG[g] for c in x if ord(c) not in font and c not in "{}\n"}
        assert not miss, (l, miss)
        old = open(d + "/TitleMenu.msbt", "rb").read()
        out["msg/%s/TitleMenu.msbt" % l] = new = one(old, g)
        if verbose:
            print(l, len(old), "->", len(new))
    assert len(out) == 9
    return out
