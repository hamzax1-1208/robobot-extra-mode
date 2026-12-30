"""Menu script patches, both with the game's own two-button popup:
- pressing Story Mode first asks "Story or Extra?" (Scn.TitleMenu.Info.ModeSelectPanel.pushBtn)
- the options button "Other Games" (it only led to the closed Nintendo eShop) asks for the language instead
  (Scn.TitleMenu.Info.OptionPanel.stateShopExplanation)
- a file whose Extra story is finished has its own medal, on the button (FileButtonSetup) and on the upper screen
  (BoardModel); KirbyIcon.CalcRank answers 5 for it
build() -> new unpacked mint/Etc.bin"""

import hashlib
import os
import struct

import mint
import paths

SCRIPT = "Scn.TitleMenu.Info.ModeSelectPanel"
DONOR = "Scn.MetaGo.Mode.Title.State.BestTimeDelete"
PAD = "Scn.GoalGame.Hero.State.CannonWait"
FUNC = "void pushBtn(Scn.TitleMenu.Info.ModeSelectPanel.ButtonInfo,Scn.TitleMenu.Info.ModeSelectPanel.State)"
EXTRA_KIND = 0x77  # understood by the program patch (modechosen)
TEXTS = ("ExtraModeAsk", "ExtraModeBtnStory", "ExtraModeBtnExtra")  # labels in TitleMenu.msbt
OPTION = "Scn.TitleMenu.Info.OptionPanel"
ASKLANG = "void stateShopExplanation()"
LANG_KIND = 0x70  # understood by the program patch (langchosen): "the other language"
LANGTEXTS = ("LanguageAsk", "LanguageBtnThis", "LanguageBtnOther")
u = lambda b, o: struct.unpack_from("<I", b, o)[0]
PAUSE = ()  # for looking for mistakes: instructions after which the script waits 20 frames


def patch_script(b, donor, pad, scene, icon):
    P = mint.parse(b)
    D = mint.parse(donor)
    X = list(P["xref"])
    sd = bytearray(P["sdata"])
    F = [(c, f) for c in P["classes"] for f in c["funcs"] if f[0] == FUNC]
    assert len(F) == 1
    q = F[0][1][2]
    assert hashlib.sha256(b[q : q + 112]).hexdigest() == "0b7bf7c73da6f65ddd4287a1b6f0dd79af9a215ee72531914508421951679435", (
        "the menu script is not the expected one"
    )

    def x(h):  # number of an outside name in this script's list
        if h not in X:
            X.append(h)
        return X.index(h)

    d = lambda i: x(D["xref"][i])  # ...taken over from the game's own yes/no example
    CTX, YESNO, SETYES, SETNO, OPEN, FIN, RES = d(0x11), d(0x12), d(0x13), d(0x14), d(0x15), d(0x0A), d(0x0B)
    m = mint.parse(scene)["xref"]
    MINTOBJ, INFO, SELPANEL, FILEINDEX = [x(m[i]) for i in (6, 7, 0xA, 0xB)]
    PERCENT = x(mint.parse(icon)["xref"][0])  # the file that is selected; ClearPercent(int)
    pd = mint.parse(pad)["xref"]
    CTR, BUT = x(pd[0x14]), x(pd[0x15])  # App.HID.GameCTR(), .button()

    def const(raw):
        while len(sd) % 4:
            sd.append(0)
        o = len(sd)
        sd.extend(raw)
        return o

    KIND = const(struct.pack("<i", EXTRA_KIND))
    ABOUT = const(struct.pack("<i", 200))
    ASK, BSTORY, BEXTRA = [const(t.encode() + b"\0") for t in TEXTS]
    while len(sd) % 4:
        sd.append(0)
    I0, I1, I2, I4, I6 = 0x14, 0x44, 0x1C, 0x20, 0x04  # existing number constants 0,1,2,4,6
    for o, v in ((I0, 0), (I1, 1), (I2, 2), (I4, 4), (I6, 6)):
        assert u(sd, o) == v
    PANE = 0x84
    assert sd[PANE : PANE + 4] == b"Dial"
    L = []
    lab = {}
    step = [0]

    def put(t):
        L.append(t)
        step[0] += 1
        if step[0] - 1 in PAUSE:
            L.extend([(0x03, 0x0F, 0x60, 0x01), (0x4A, 0x0F, 0xFF, 0xFF)])

    def op(o, z=0xFF, x_=0xFF, y=0xFF):
        put((o, z, x_, y))

    def lng(o, z, v):
        put((o, z, v & 255, v >> 8))

    def at(n):
        lab[n] = len(L)

    def jump(o, z, n):
        L.append((o, z, n))

    def cancel_check(key, flag):  # if this button was just pressed: r3 = flag
        lng(0x03, 8, key)
        lng(0x47, 6, 0x39)
        L.append((0x41, 6, 2, 0))
        op(flag, 3)

    def text(r, o):
        lng(0x04, r + 1, o)
        lng(0x45, r, 0x5C)  # r = App.Message.TextTitleMenu(name)

    # registers: r0 panel, r1 pressed button, r2 next state, r3 "B pressed", r4 popup settings, r5.. work
    op(0x42, 0x12, 2, 1)
    op(0x0A, 4, 1, 0x22)
    lng(0x47, 3, 0x44)  # button.push()
    at("push")
    op(0x0A, 4, 1, 0x22)
    lng(0x47, 3, 0x45)
    jump(0x41, 3, "pushed")
    lng(0x03, 3, I1)
    op(0x4A, 3)
    jump(0x3F, 0xFF, "push")
    at("pushed")
    op(0x0A, 6, 0, 5)
    lng(0x47, 5, 6)
    lng(0x47, 4, 7)
    lng(0x47, 3, 0x4B)
    lng(0x46, 3, 0x4C)  # focusFrame().reset()
    op(0x0A, 4, 1, 0x21)
    op(0x0F, 0, 4, 0x28)  # mFocusedBtnKind = button kind
    lng(0x03, 3, I6)
    op(0x27, 3, 2, 3)
    jump(0x41, 3, "go")  # leaving the menu?
    op(0x0A, 4, 1, 0x20)
    op(0x0F, 0, 4, 0x6D)  # mEndSceneKind = scene
    op(0x0A, 4, 1, 0x21)
    lng(0x03, 5, I4)
    op(0x27, 4, 4, 5)
    jump(0x41, 4, "go")  # Story Mode button?
    op(0x0A, 8, 0, 5)
    lng(0x47, 7, 6)
    lng(0x47, 6, MINTOBJ)
    lng(0x60, 6, INFO)
    op(0x0A, 6, 6, SELPANEL)
    op(0x0A, 6, 6, FILEINDEX)
    lng(0x03, 7, ABOUT)
    op(0x11, 6, 6, 7)
    lng(0x45, 5, PERCENT)  # ClearPercent(200 + file): the program puts this file's progress on the two buttons
    op(0x01, 3)  # B pressed = false (01 = false, 02 = true)
    lng(0x4D, 4, CTX)
    lng(0x45, 4, YESNO)  # settings = YesNoDefault(); only ONE: they take 0x380 bytes, two do not fit here
    op(0x05, 5, 4)
    text(6, BEXTRA)
    lng(0x46, 5, SETYES)
    op(0x05, 5, 4)
    text(6, BSTORY)
    lng(0x46, 5, SETNO)
    op(0x0A, 7, 0, 5)
    lng(0x47, 6, 6)
    lng(0x47, 5, 0x5A)  # r5 = the menu's popup
    lng(0x4D, 6, 0x0F)
    op(0x0A, 10, 0, 5)
    lng(0x47, 9, 6)
    lng(0x47, 8, 7)
    lng(0x03, 9, I0)
    lng(0x47, 7, 0x17)
    lng(0x04, 8, PANE)
    lng(0x47, 6, 0x11)  # where it is shown
    op(0x05, 7, 4)
    text(8, ASK)
    op(0x06, 9, 0x80 | I4 // 4, 0x80 | I1 // 4)
    lng(0x03, 11, I0)
    lng(0x46, 5, OPEN)
    lng(0x4F, 6, 0x0F)  # yes/no, "no" (Story) selected, centre
    at("wait")
    op(0x0A, 7, 0, 5)
    lng(0x47, 6, 6)
    lng(0x47, 5, 0x5A)
    op(0x05, 6, 5)
    lng(0x47, 5, FIN)
    jump(0x40, 5, "done")
    lng(0x4D, 7, 0x36)
    lng(0x45, 8, CTR)
    lng(0x47, 7, BUT)  # the real buttons (the menu's own reader is off during a popup): B = back, A = really chosen
    cancel_check(I2, 0x02)
    cancel_check(I1, 0x01)
    lng(0x4F, 7, 0x36)
    lng(0x03, 5, I1)
    op(0x4A, 5)
    jump(0x3F, 0xFF, "wait")
    at("done")
    lng(0x4F, 4, CTX)
    jump(0x41, 3, "chosen")
    lng(0x03, 2, I0)
    jump(0x3F, 0xFF, "go")  # B: back to the menu (state Main)
    at("chosen")
    op(0x0A, 7, 0, 5)
    lng(0x47, 6, 6)
    lng(0x47, 5, 0x5A)
    op(0x05, 6, 5)
    lng(0x47, 5, RES)
    lng(0x03, 6, I0)
    op(0x27, 5, 5, 6)
    jump(0x41, 5, "go")
    lng(0x03, 4, KIND)
    op(0x0F, 0, 4, 0x6D)  # "yes" = Extra Mode
    at("go")
    op(0x06, 3, 0, 2)
    op(0x0A, 5, 3, 0x3B)
    op(0x05, 6, 4)
    lng(0x46, 5, 0x32)
    lng(0x03, 3, I1)
    op(0x4A, 3)
    op(0x43, 0xFF, 0xFF, 0)
    return finish(b, q, L, lab, sd, X)


def finish(b, q, L, lab, sd, X):
    """turn the list of steps into code and hang it, the new constants and the new names behind the script; q = place of
    the function that is replaced"""
    code = b""
    for i, t in enumerate(L):
        if len(t) == 3:
            v = (lab[t[2]] - i) & 0xFFFF
            t = (t[0], t[1], v & 255, v >> 8)
        code += bytes(t)
    # new pieces go to the end of the script; the old ones stay where they are
    b = bytearray(b)
    assert len(b) == u(b, 8)
    while len(b) % 4:
        b.append(0)
    a_sd = len(b)
    b += struct.pack("<I", len(sd)) + sd
    a_xr = len(b)
    b += struct.pack("<I", len(X)) + b"".join(X)
    a_co = len(b)
    b += code
    struct.pack_into("<2I", b, 0x14, a_sd, a_xr)
    struct.pack_into("<I", b, 8, len(b))
    n = 0
    for i in range(u(b, u(b, 0x1C))):
        c = u(b, u(b, 0x1C) + 4 + 4 * i)
        f = u(b, c + 12)
        for j in range(u(b, f)):
            p = u(b, f + 4 + 4 * j)
            if u(b, p + 8) == q:
                struct.pack_into("<I", b, p + 8, a_co)
                n += 1
    assert n == 1
    return bytes(b)


MEDAL = "ExtraWon"
ICON = "Scn.TitleMenu.KirbyIcon"
FILEBTN = "Scn.TitleMenu.Info.FileButtonSetup"
BOARD = "Scn.TitleMenu.FileBoard.BoardModel"
WON = 5


def append(b, sd, code, q):
    """hang new constants and new code behind a script -> script, place of the code (same remainder as q, jumps count in fours)"""
    b = bytearray(b)
    assert len(b) == u(b, 8)
    while len(b) % 4:
        b.append(0)
    a_sd = len(b)
    b += struct.pack("<I", len(sd)) + sd
    while len(b) % 4 != q % 4:
        b.append(0)
    a = len(b)
    b += code
    struct.pack_into("<I", b, 0x14, a_sd)
    struct.pack_into("<I", b, 8, len(b))
    return b, a


def jumpto(frm, to):
    v = (to - frm) // 4
    assert (to - frm) % 4 == 0 and -0x8000 <= v < 0x8000
    return bytes((0x3F, 0xFF, v & 255, v >> 8 & 255))


def patch_icon(b):
    """CalcRank(file): first asks the program "is Extra Mode finished in this file?" (ClearPercent(100 + file)); yes = 5"""
    P = mint.parse(b)
    f = P["classes"][0]["funcs"]
    assert len(f) == 1
    q = f[0][2]
    end = b.find(bytes.fromhex("43ffff00"), q)
    old = b[q : end + 4]
    assert (
        old[:12] == bytes.fromhex("42060102 050401ff 45030000") and P["sdata"][0x14:0x18] == bytes.fromhex("28000000") and len(old) % 4 == 0
    )
    sd = bytearray(P["sdata"])
    assert len(sd) % 4 == 0
    H = len(sd)
    sd += struct.pack("<2i", 100, WON)
    assert u(sd, 0) == 0 and H // 4 < 0x80
    head = [
        old[:4],
        bytes((0x11, 4, 1, 0x80 | H // 4)),
        bytes((0x45, 3, 0, 0)),
        bytes((0x03, 5, 0, 0)),
        bytes((0x27, 4, 3, 5)),
        bytes((0x40, 4, 3, 0)),
        bytes((0x03, 0, H + 4, 0)),
    ]
    body = old[4:]
    n = len(body) // 4  # not finished: on to the original steps
    head.append(bytes((0x3F, 0xFF, n, 0)))
    b, a = append(b, sd, b"".join(head) + body, q)
    k = 0
    for i in range(u(b, u(b, 0x1C))):
        c = u(b, u(b, 0x1C) + 4 + 4 * i)
        t = u(b, c + 12)
        for j in range(u(b, t)):
            p = u(b, t + 4 + 4 * j)
            if u(b, p + 8) == q:
                struct.pack_into("<I", b, p + 8, a)
                k += 1
    assert k == 1
    return bytes(b)


def patch_button(b):
    """file button: rank 5 (no branch of the original) plays the animation with the new medal"""
    P = mint.parse(b)
    at_ = [
        i
        for i in range(len(b) - 24)
        if b[i : i + 4] == bytes.fromhex("270a0809") and b[i + 4 : i + 12] == bytes.fromhex("400a1900 3fff1c00")
    ]
    assert len(at_) == 1
    j = at_[0] + 8
    back = j + 4 * 0x1C
    plat = bytes.fromhex("050906ff 47080500 04099400 46080e00")
    i = b.find(plat)
    assert (
        b.count(plat) == 1 and i + 16 == back and P["sdata"][0x94:0x9D] == b"Platinum\0"
    )  # the last branch, right before the common way on
    sd = bytearray(P["sdata"])
    while len(sd) % 4:
        sd.append(0)
    o = len(sd)
    sd += MEDAL.encode() + b"\0"
    code = plat[:8] + bytes((4, 9, o & 255, o >> 8)) + plat[12:]
    b, a = append(b, sd, code + bytes(4), j)
    b[j : j + 4] = jumpto(j, a)
    b[a + 16 : a + 20] = jumpto(a + 16, back)
    return bytes(b)


def patch_board(b):
    """upper screen: rank 5 (the original has an empty name there) loads the model with the new medal"""
    P = mint.parse(b)
    old = bytes.fromhex("0409a802")
    i = b.find(old)
    assert b.count(old) == 1 and b[i - 8 : i] == bytes.fromhex("04098402 3fff0200") and P["sdata"][0x2A8] == 0, P["sdata"][
        0x2A0:0x2B0
    ].hex()
    sd = bytearray(P["sdata"])
    while len(sd) % 4:
        sd.append(0)
    o = len(sd)
    sd += b"TitleMenu/FileMedal/%sModel\0" % MEDAL.encode()
    b, _ = append(b, sd, b"", 0)
    b[i : i + 4] = bytes((4, 9, o & 255, o >> 8))
    return bytes(b)


def patch_option(b, donor, shop, scene):
    P = mint.parse(b)
    D = mint.parse(donor)
    X = list(P["xref"])
    sd = bytearray(P["sdata"])
    q = [f for c in P["classes"] for f in c["funcs"] if f[0] == ASKLANG]
    assert len(q) == 1
    q = q[0][2]
    assert hashlib.sha256(b[q : q + 28]).hexdigest() == "4810a37fba1cdcac07fbfb09bed31381e90ce62dc652ee1d98fce68f00376032", (
        "the options script is not the expected one"
    )
    # the button now always leads to the question (state 6) and never to the shop (state 3)
    call = bytes.fromhex("0608069a 44073000")
    at_ = b.find(call)
    assert at_ > 0 and b.count(call) == 1
    b = bytearray(b)
    b[at_ + 3] = 0x80 | 0xA8 // 4
    b = bytes(b)

    def x(h):
        if h not in X:
            X.append(h)
        return X.index(h)

    d = lambda i: x(D["xref"][i])
    CTX, YESNO, SETYES, SETNO, OPEN = d(0x11), d(0x12), d(0x13), d(0x14), d(0x15)
    s = mint.parse(shop)["xref"]
    RESULT, SHOPJUMP, REQUEST = x(s[0x0E]), x(s[0x0F]), x(s[0x1B])  # Dialog.result(), Component.shopJump(), ShopJump.request(target)
    m = mint.parse(scene)["xref"]
    PANEL, STATE, KINDOFEND = x(m[0x08]), x(m[0x1B]), x(m[0x26])  # MintObj.mModeSelectPanel, ModeSelectPanel.mState, .mEndSceneKind

    def const(raw):
        while len(sd) % 4:
            sd.append(0)
        o = len(sd)
        sd.extend(raw)
        return o

    OTHER = const(struct.pack("<i", LANG_KIND))
    FOUR = const(struct.pack("<i", 4))
    ASK, BTHIS, BOTHER = [const(t.encode() + b"\0") for t in LANGTEXTS]
    while len(sd) % 4:
        sd.append(0)
    I0, I1, I6, I15 = 0x00, 0x08, 0xA8, 0x34
    MAIN = 0x38
    assert [u(sd, o) for o in (I0, I1, I6, I15, MAIN)] == [0, 1, 6, 15, 5]
    PANE = 0x74
    assert sd[PANE : PANE + 8] == b"DialogN\0"
    L = []
    lab = {}

    def op(o, z=0xFF, x_=0xFF, y=0xFF):
        L.append((o, z, x_, y))

    def lng(o, z, v):
        op(o, z, v & 255, v >> 8)

    def at(n):
        lab[n] = len(L)

    def jump(o, z, n):
        L.append((o, z, n))

    def text(r, o):
        lng(0x04, r + 1, o)
        lng(0x45, r, 0x26)  # r = App.Message.TextTitleMenu(name)

    def popup(r):
        op(0x0A, r + 2, 0, 6)
        lng(0x47, r + 1, 7)
        lng(0x47, r, 0x35)  # r = the menu's popup

    def screen(r):
        op(0x0A, r + 2, 0, 6)
        lng(0x47, r + 1, 7)
        lng(0x47, r, 8)  # r = the lower screen

    def pause(r):
        lng(0x03, r, I1)
        op(0x4A, r)  # wait one frame

    # registers: r0 panel, r1 popup settings, r2.. work
    op(0x42, 0x10, 0, 1)
    lng(0x4D, 1, CTX)
    lng(0x45, 1, YESNO)  # settings = YesNoDefault()
    op(0x05, 2, 1)
    text(3, BOTHER)
    lng(0x46, 2, SETYES)
    op(0x05, 2, 1)
    text(3, BTHIS)
    lng(0x46, 2, SETNO)
    popup(2)  # r2 = popup, r3 = where it is shown, r4 = settings, r5 = question
    lng(0x4D, 3, 5)
    screen(5)
    lng(0x03, 6, I0)
    lng(0x47, 4, 9)
    lng(0x04, 5, PANE)
    lng(0x47, 3, 0x25)
    op(0x05, 4, 1)
    text(5, ASK)
    op(0x06, 6, 0x80 | FOUR // 4, 0x80 | I1 // 4)
    lng(0x03, 8, I0)
    lng(0x46, 2, OPEN)
    lng(0x4F, 3, 5)  # yes/no, "no" (this language) selected, centre
    at("wait")
    popup(3)
    op(0x05, 4, 3)
    lng(0x47, 3, 0x37)
    jump(0x41, 3, "closed")
    pause(3)
    jump(0x3F, 0xFF, "wait")  # while isBusy()
    at("closed")
    lng(0x4F, 1, CTX)
    popup(3)
    op(0x05, 4, 3)
    lng(0x47, 3, RESULT)
    lng(0x03, 4, I0)
    op(0x27, 3, 3, 4)
    jump(0x41, 3, "stay")
    op(0x0A, 4, 0, 6)
    lng(0x47, 3, SHOPJUMP)
    lng(0x03, 4, OTHER)
    lng(0x46, 3, REQUEST)  # "yes": the program notes the other language...
    op(0x0A, 4, 0, 6)
    lng(0x47, 3, 7)
    lng(0x47, 2, 0x0D)
    lng(0x60, 2, 0x0E)
    op(0x0A, 2, 2, PANEL)  # ...and the menu ends like with its own buttons, next scene = title (1)
    lng(0x03, 3, I1)
    op(0x0F, 2, 3, KINDOFEND)
    op(0x0A, 4, 2, STATE)
    lng(0x03, 5, I6)
    lng(0x46, 4, 0x20)
    at("end")
    pause(3)
    jump(0x3F, 0xFF, "end")
    at("stay")
    screen(4)
    lng(0x47, 3, 0x1C)
    lng(0x46, 3, 0x1D)  # focus frame back to the button, state Main
    screen(4)
    lng(0x03, 5, I15)
    lng(0x47, 3, 0x11)
    lng(0x46, 3, 0x1E)
    op(0x0A, 4, 0, 0x1F)
    lng(0x03, 5, MAIN)
    lng(0x46, 4, 0x20)
    pause(3)
    op(0x43, 0xFF, 0xFF, 0)
    return finish(b, q, L, lab, sd, X)


SETUP = "Scn.TitleMenu.Info.Setup"
ARENA = "Scn.Arena.SceneState.State.Init"
STACK = 0x200


def patch_setup(b, arena, panel, reg=0x0D, own=7):
    """the popup's settings need 0x380 bytes of script memory; the panel (menu: registers 0x0d.., 7; options: 0x11..,
    0x0c) gets 0x200 words instead of the small default,
    with the same sized call the game uses for its Arena (Mint.FiberState Generic(register,int))"""
    P = mint.parse(b)
    X = list(P["xref"])
    sd = bytearray(P["sdata"])
    big = mint.parse(arena)["xref"][0x55]
    t = X.index(mint.parse(panel)["classes"][0]["hash"])
    old = bytes((0x0D, reg, t, 0, 0x0B, reg + 1, t, 0, 0x05, reg + 2, own, 0xFF, 0x45, reg - 1, 0x25, 0))
    q = b.find(old)  # the panel's own creation, found by its type
    assert q > 0 and b.count(old) == 1 and len(sd) % 4 == 0 and len(sd) < 0x200
    if big not in X:
        sd += struct.pack("<i", STACK)
        X.append(big)  # (second panel: name and size are there already)
    k = 0x80 | (len(sd) - 4) // 4
    n = X.index(big)
    assert n < 256 and u(sd, len(sd) - 4) == STACK
    b = bytearray(b)
    b[q : q + 16] = old[:8] + bytes((6, reg + 2, own, k, 0x45, reg - 1, n, 0))  # r15 = panel, r16 = size (menu)
    while len(b) % 4:
        b.append(0)
    a_sd = len(b)
    b += struct.pack("<I", len(sd)) + sd
    a_xr = len(b)
    b += struct.pack("<I", len(X)) + b"".join(X)
    struct.pack_into("<2I", b, 0x14, a_sd, a_xr)
    struct.pack_into("<I", b, 8, len(b))
    return bytes(b)


def replace(arc, name, new):
    """put a changed script into the archive; everything behind it moves, all pointers are corrected"""
    d = arc
    n, t = u(d, 0x1C), u(d, 0x20)
    m, ns = u(d, 0x14), u(d, 0x18)
    assert u(d, 8) == len(d)
    for i in range(n):
        a, o = struct.unpack_from("<2I", d, t + 8 * i)
        if mint.s(d, a) == name:
            break
    else:
        raise SystemExit("script not found")
    end = o + u(d, o + 8)
    end4 = (end + 3) & ~3
    new += bytes(-len(new) % 4)
    D = len(new) - (end4 - o)
    assert not any(d[end:end4])
    r = bytearray(d[:o] + new + d[end4:])
    mv = lambda v: v + D if v >= end4 else v
    struct.pack_into("<I", r, 8, len(r))
    for i in range(m):
        p = ns + 20 * i
        struct.pack_into("<I", r, p, mv(u(r, p)))
    for i in range(n):
        p = t + 8 * i
        struct.pack_into("<2I", r, p, mv(u(r, p)), mv(u(r, p + 4)))
    return bytes(r)


def check(old, new):
    """every script and name other than the changed one must read exactly as before"""

    def all_(d):
        n, t = u(d, 0x1C), u(d, 0x20)
        m, ns = u(d, 0x14), u(d, 0x18)
        N = [(mint.s(d, u(d, ns + 20 * i)), d[ns + 20 * i + 4 : ns + 20 * i + 20]) for i in range(m)]
        S = []
        for i in range(n):
            a, o = struct.unpack_from("<2I", d, t + 8 * i)
            S.append((mint.s(d, a), d[o : o + u(d, o + 8)]))
        return N, S

    (n0, s0), (n1, s1) = all_(old), all_(new)
    assert n0 == n1 and [a for a, b in s0] == [a for a, b in s1]
    ch = [a for (a, b), (c, e) in zip(s0, s1) if b != e]
    assert sorted(ch) == sorted([SCRIPT, SETUP, OPTION, ICON, FILEBTN, BOARD]), ch
    assert old[u(old, 0x18) + 20 * u(old, 0x14) : u(old, 0x20)] == new[u(old, 0x18) + 20 * u(old, 0x14) : u(old, 0x20)]
    return ch


def build():
    d = open(os.path.join(paths.CACHE, "Etc.bin"), "rb").read()
    S = {}
    n, t = u(d, 0x1C), u(d, 0x20)
    for i in range(n):
        a, o = struct.unpack_from("<2I", d, t + 8 * i)
        S[mint.s(d, a)] = d[o : o + u(d, o + 8)]
    r = replace(d, SCRIPT, patch_script(S[SCRIPT], S[DONOR], S[PAD], S["Scn.TitleMenu.SceneState.ModeSelect"], S[ICON]))
    r = replace(replace(replace(r, ICON, patch_icon(S[ICON])), FILEBTN, patch_button(S[FILEBTN])), BOARD, patch_board(S[BOARD]))
    r = replace(r, SETUP, patch_setup(patch_setup(S[SETUP], S[ARENA], S[SCRIPT]), S[ARENA], S[OPTION], 0x11, 0x0C))
    r = replace(r, OPTION, patch_option(S[OPTION], S[DONOR], S["Scn.TitleMenu.Info.ShopDialog"], S["Scn.TitleMenu.SceneState.ModeSelect"]))
    check(d, r)
    return r
