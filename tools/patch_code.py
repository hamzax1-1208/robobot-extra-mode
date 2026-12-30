"""Extra Mode program patch: assembles the new code + hooks. build() -> [(address, bytes)]"""

import os
import re
import struct
import sys

from keystone import KS_ARCH_ARM, KS_MODE_ARM, Ks

import armor
import gold
import items
import music
import paths
import titles

CAVE, CAVE_END = 0x6784E0, 0x679000
PATTERNS, PATTERNS_END = 0x6DF540, 0x6DFC00  # unused end of the read-only data: the list of names
FLAG, PHASE2, DIRTY, LANG, DUEL = (
    0x71DFF0,
    0x71DFF1,
    0x71DFF4,
    0x71DFF5,
    0x71DFF6,
)  # unused end of the program's data page (zero at start); +2,+3 = the last map opened
# what the Extra save has, for the menu: +0..2 per cent of file 1..3, +3 = has been read, +4..6 story finished; the byte
# before it = file of the Story/Extra question
EXINFO = 0x71DFF8
TEXTBUF = 0x71DF00  # two short texts (64 bytes each)
LANGBYTE = 0x2732  # unused byte in the shared part of the save: 0 never chosen, 1 the system's language, 2 Turkish
LANG_KIND = 0x70  # value the options script passes for "the other language"
NAMES = (
    [f.split(".")[0] + "." for f in gold.FILES] + titles.PATTERNS + music.patterns() + items.PATTERNS + armor.PATTERNS
    # files with an Extra Mode copy (up to the first dot; * = any folder): gold Code Cubes, EX titles, boss music, stars and
    # 1-Ups, white Robobot Armor
)
MAPNAMES = ["map/Step/Level", "map/Step/Etc/ArenaEx/Boss1"]  # Extra Mode's own maps; 10, 11, 12 = the extra fights of Area 6, 15 = Soul
EXTRA_KIND = 0x77  # value the menu script passes for "Extra Mode"
SRC = r"""
@ ---- is this an EX fight? (one check, used by scripts and by the resource loader)
isex:
    ldr   r1, =FLAG
    ldrb  r1, [r1]
    cmp   r1, #0
    movne r0, #1
    bxne  lr
    push  {r4, r5, r6, lr}
    b     0x4fd170
@ ---- opening a game file (r4 = "rom:/..."): Extra Mode has its own maps (map/StpX/..), gold Code Cubes and EX titles (gfe/.., lye/.., ptel/.., mse/..)
path:
    ldr   r1, =LANG
    ldrb  r1, [r1]
    cmp   r1, #0
    bne   turkish
path2:
    ldr   r1, =FLAG
    ldrb  r1, [r1]
    cmp   r1, #0
    beq   path_out
    ldr   r2, =PATTERNS
p1: ldrb  r1, [r2]
    cmp   r1, #0
    beq   path_out                      @ end of the list: an ordinary file
    add   r3, r4, #5
p2: ldrb  r1, [r2], #1
    cmp   r1, #0
    beq   path_hit
    cmp   r1, #0x2a
    beq   p4
    ldrb  r12, [r3], #1
    cmp   r1, r12
    beq   p2
p3: ldrb  r1, [r2], #1                  @ no match: go to the next name (each starts at a multiple of 4)
    cmp   r1, #0
    bne   p3
    add   r2, r2, #3
    bic   r2, r2, #3
    b     p1
p4: ldrb  r12, [r3], #1                 @ '*': skip the rest of this folder name
    cmp   r12, #0
    beq   p3
    cmp   r12, #0x2f
    bne   p4
    sub   r3, r3, #1
    b     p2
path_hit:
    ldrb  r1, [r4, #6]
    cmp   r1, #0x61                     @ "ma" = a map
    movne r1, #0x65                     @ 'e' = the Extra Mode copy
    strbne r1, [r4, #7]
    bne   path_out
    mov   r1, #0x74
    strb  r1, [r4, #10]
    mov   r1, #0x70
    strb  r1, [r4, #11]
    mov   r1, #0x58
    strb  r1, [r4, #12]
path_out:
    mov   r1, r4
    bx    lr
turkish:                                @ Turkish is on: msg/US_English/.. -> msg/TR_Turkish/.., ..ENG.. -> ..TUR..
    ldrb  r1, [r4, #5]
    cmp   r1, #0x6d                     @ "ms" = a text file
    ldrbeq r1, [r4, #6]
    cmpeq r1, #0x73
    add   r3, r4, #9
    bne   t2
    ldrb  r1, [r4, #12]
    cmp   r1, #0x45                     @ "..En" of US_English
    bne   path2
    adr   r2, trname
t1: ldrb  r1, [r2], #1
    cmp   r1, #0
    beq   path2
    strb  r1, [r3], #1
    b     t1
t2: ldrb  r1, [r3], #1                  @ look for ".ENG." or "_ENG."
    cmp   r1, #0
    beq   path2
    cmp   r1, #0x45
    ldrbeq r1, [r3]
    cmpeq r1, #0x4e
    ldrbeq r1, [r3, #1]
    cmpeq r1, #0x47
    ldrbeq r1, [r3, #2]
    cmpeq r1, #0x2e
    bne   t2
    ldrb  r1, [r3, #-2]
    cmp   r1, #0x2e
    cmpne r1, #0x5f
    bne   t2
    mov   r1, #0x54
    strb  r1, [r3, #-1]
    mov   r1, #0x55
    strb  r1, [r3]
    mov   r1, #0x52
    strb  r1, [r3, #1]
    b     path2
trname: STR(TR_Turkish)
region:                                 @ hook at 0x42b700, "which region?": while Turkish is on all names are built like in the US version...
    ldr   r0, =LANG
    ldrb  r0, [r0]
    cmp   r0, #0
    movne r0, #1
    bxne  lr
    push  {r4, lr}
    b     0x42b704
language:                               @ hook at 0x42b830, "which language?": ...and in English
    ldr   r0, =LANG
    ldrb  r0, [r0]
    cmp   r0, #0
    movne r0, #1
    bxne  lr
    push  {r4, lr}
    b     0x42b834
langchosen:                             @ hook at 0x1b273c (this, target): the options screen asks for the other language
    cmp   r1, #LANG_KIND
    ldrne r0, =0x70a7f0
    bne   0x1b2740
    push  {r4, lr}
    bl    0x40a6c8
    ldr   r1, =LANG
    ldrb  r1, [r1]
    cmp   r1, #0
    movne r2, #1
    moveq r2, #2
    ldr   r1, =LANGBYTE
    strb  r2, [r0, r1]
    ldr   r0, =DIRTY                    @ the title screen saves it (see leave) and switches over
    mov   r1, #1
    strb  r1, [r0]
    pop   {r4, pc}
stream:                                 @ hook at 0x643d74: opening a music file, r1 = "rom:/snd/stream/.." -> Extra Mode's own boss music in sne/stream
    push  {r0, r1, r2, r3, r4, lr}
    mov   r4, r1
    bl    path2
    pop   {r0, r1, r2, r3, r4, lr}
    b     0x163d84
@ ---- the Soul fight reuses the last story map number (0x115) with the True Arena's Boss15 contents
soulidx:                                @ r1 = map number, may change r12
    cmp   r1, #0xf9
    beq   duelidx
    ldr   r12, =PHASE2
    ldrb  r12, [r12]
    cmp   r12, #0
    bxeq  lr
    ldr   r12, =0x115
    cmp   r1, r12
    ldreq r1, =0x13c
    bx    lr
duelidx:                                @ the extra fights of Area 6 reuse Haltmann's room number (0xf9) with the True Arena's Boss10, 11, 12 contents
    ldr   r12, =DUEL
    ldrb  r12, [r12]
    cmp   r12, #0
    addne r1, r12, #0x100
    addne r1, r1, #0x36                 @ 1 = Dark Matter Clone, 2 = Sectonia Clone, 3 = Galacta Knight
    bx    lr
afterhaltmann:                          @ hook at 0x193eb0 (replaces "add r1, sb, #4"): Haltmann's room is over with a victory
    ldr   r1, =FLAG
    ldrb  r0, [r1]
    cmp   r0, #0
    beq   ah_go
    ldrb  r0, [r1, #DUEL-FLAG]
    add   r0, r0, #1
    cmp   r0, #3
    movhi r0, #0
    strb  r0, [r1, #DUEL-FLAG]
    bls   0x193e80                      @ same path as Mecha Knight -> Haltmann: next map is 0xf9 (again), and a retry starts there
ah_go:
    add   r1, sb, #4
    b     0x193eb4
mappath:
    push  {r4, lr}
    bl    soulidx
    ldr   r12, =FLAG
    strh  r1, [r12, #2]                 @ note the last map opened (useful for debugging)
    b     0x4bf364
mapkey:
    push  {r4, lr}
    bl    soulidx
    b     0x4bf3d0
screwmap:                               @ "is this the drill battle map?" -> no during the Soul fight
    ldr   r1, =PHASE2
    ldrb  r1, [r1]
    cmp   r1, #0
    movne r0, #0
    bxne  lr
    sub   r1, r0, #0x100
    b     0x4bf73c
resources:                              @ load the True Arena's asset list for the Soul fight and for Galacta Knight
    push  {r4, r5, r6, lr}
    add   r4, r0, #0x300
    ldrh  r5, [r4, #0x76]
    mov   r6, r1
    mov   r1, r5
    bl    soulidx
    strh  r1, [r4, #0x76]
    mov   r1, r6
    bl    0x1a32b0
    strh  r5, [r4, #0x76]
    pop   {r4, r5, r6, pc}
@ ---- final battle order: ... ship -> drill -> (Extra: Soul fight) -> ending
afterdrill:                             @ hook at 0x19402c, replaces "add r1, sb, #4"
    ldr   r1, =FLAG
    ldrb  r0, [r1]
    cmp   r0, #0
    beq   ad_end
    ldrb  r0, [r1, #1]
    eor   r0, r0, #1
    strb  r0, [r1, #1]
    cmp   r0, #1
    ldreq r2, =0x9ac
    beq   0x194004                      @ same path as ship -> drill: next map is 0x115 again
ad_end:                                 @ the story is won: keep the lives of the last battle (the game saves right after this)
    ldr   r1, [sb, #0x11c]
    ldr   r2, [sb, #0x120]
    bl    keep
    ldr   r1, =DIRTY
    mov   r0, #0
    strb  r0, [r1]
    add   r1, sb, #4
    b     0x194030
shipdone:                               @ hook at 0x194000: ship beaten, the drill battle always comes first
    ldr   r1, =PHASE2
    mov   r0, #0
    strb  r0, [r1]
    ldr   r2, =0x9ac
    b     0x194004
@ ---- separate save file
idle:                                   @ r5 = save manager; waits until no save job is running
    push  {r3, lr}
i1: mov   r0, r5
    bl    0x1bd4fc
    cmp   r0, #0
    popeq {r3, pc}
    ldr   r0, =1000000
    mov   r1, #0
    bl    0x105ca8
    b     i1
flush:                                  @ carry out a save the game has asked for (or changed lives) but not done yet
    push  {r4, lr}
    ldr   r0, =0x70a7f0
    ldr   r0, [r0]
    bl    0x105ed8
    bl    0x4be784
    ldr   r2, =DIRTY
    ldrb  r1, [r0]
    ldrb  r3, [r2]
    orrs  r1, r1, r3
    popeq {r4, pc}
    mov   r1, #0
    strb  r1, [r0]
    strb  r1, [r2]
    mov   r0, r5
    bl    0x1bd314
    bl    idle
    pop   {r4, pc}
mgr:
    push  {r3, lr}
    ldr   r0, =0x70a7f0
    ldr   r0, [r0]
    bl    0x105ec8
    mov   r5, r0
    pop   {r3, pc}
load:                                   @ returns r0 = 1 when the file was read
    push  {r3, lr}
    mov   r0, r5
    bl    0x1bd330
    bl    idle
    ldrb  r0, [r5, #0x220]              @ "ok" flag...
    ldr   r1, [r5, #0x228]              @ ...and error type (1 = file not found leaves "ok" set)
    cmp   r1, #0
    movne r0, #0
    pop   {r3, pc}
enter:                                  @ switch to Extra Mode and its own save
    push  {r4, r5, r6, lr}
    ldr   r6, =FLAG
    ldrb  r0, [r6]
    cmp   r0, #0
    popne {r4, r5, r6, pc}
    bl    mgr
    bl    idle
    bl    flush
    ldr   r4, =0x6f56a4
    adr   r0, extraname
    str   r0, [r4]
    mov   r0, #1
    strh  r0, [r6]                      @ FLAG=1, PHASE2=0
    bl    load
    cmp   r0, #0
    popne {r4, r5, r6, pc}
    ldr   r0, =0x70a7f0                 @ first time: start with three empty files
    ldr   r0, [r0]
    bl    0x105ed8
    bl    0x4be77c
    ldr   r1, =0x2738
    add   r0, r0, r1
    ldr   r1, =0x345c
    bl    0x51c6cc
    mov   r0, r5
    bl    0x1bd314
    bl    idle
    pop   {r4, r5, r6, pc}
extraname: STR16(data:/extramod.dat)
leave:                                  @ menu/title starts: save changed lives, and go back to the normal save
    push  {r4, r5, r6, lr}
    ldr   r6, =FLAG
    ldrb  r0, [r6]
    ldr   r1, =DIRTY
    ldrb  r1, [r1]
    orrs  r0, r0, r1
    popeq {r4, r5, r6, pc}
    bl    mgr
    bl    idle
    bl    flush
    ldrb  r0, [r6]
    cmp   r0, #0
    popeq {r4, r5, r6, pc}              @ normal story: nothing else to do
    bl    note
    ldr   r4, =0x6f56a4
back:                                   @ r4 = place of the file name, r6 = FLAG: read the normal save again
    ldr   r0, =0x6df302
    str   r0, [r4]
    bl    load
    cmp   r0, #0
    adreq r0, extraname                 @ could not read it: stay on the Extra save, never overwrite the normal one
    streq r0, [r4]
    moveq r0, #1
    movne r0, #0
    strh  r0, [r6]
    pop   {r4, r5, r6, pc}
peek:                                   @ first title screen: look into the Extra save (if there is one) for the menu
    push  {r4, r5, r6, lr}
    ldr   r6, =FLAG
    bl    mgr
    bl    idle
    bl    flush
    ldr   r4, =0x6f56a4
    adr   r0, extraname
    str   r0, [r4]
    bl    load
    cmp   r0, #0
    beq   pk1
    bl    note
pk1:
    mov   r0, #1
    strb  r0, [r6, #EXINFO+3-FLAG]
    b     back
note:                                   @ the Extra save is in memory: remember the progress of its three files
    push  {r3, r4, r5, r6, r7, lr}
    mov   r4, #0
    ldr   r5, =EXINFO
n1: mov   r0, r4
    bl    0x24f13c                      @ empty?
    cmp   r0, #0
    movne r0, #0
    movne r7, #0
    bne   n2
    mov   r0, r4
    bl    0x40a6e0
    ldrb  r7, [r0, #1]
    bl    0x48aef0
n2: strb  r0, [r5, r4]
    add   r0, r5, #4
    strb  r7, [r0, r4]
    add   r4, r4, #1
    cmp   r4, #3
    bne   n1
    pop   {r3, r4, r5, r6, r7, pc}
percent:                                @ hook at 0x24f14c (file): how much is done? For the menu scripts also: 100 + file = is Extra Mode finished? 200 + file = the Story/Extra question is about this file
    cmp   r0, #100
    bhs   pc1
    push  {r4, lr}
    b     0x24f150
pc1: ldr  r1, =EXINFO
    subs  r2, r0, #200
    strbhs r2, [r1, #-1]
    and   r0, r0, #3
    add   r0, r0, #4
    ldrb  r0, [r1, r0]
    bx    lr
titletext:                              @ hook at 0x499b7c (name of a text in TitleMenu.msbt): '#' on the two buttons of the question becomes the progress of the file
    push  {r4, r5, r6, lr}
    mov   r4, r0
    bl    tx0
    ldrb  r1, [r4]
    cmp   r1, #0x45                     @ "ExtraModeBtn.."
    ldrbeq r1, [r4, #5]
    cmpeq r1, #0x4d
    ldrbeq r1, [r4, #9]
    cmpeq r1, #0x42
    popne {r4, r5, r6, pc}
    mov   r5, r0
    ldrb  r4, [r4, #12]                 @ S(tory) or E(xtra)
    ldr   r1, =EXINFO
    ldrb  r0, [r1, #-1]
    ldr   r6, =TEXTBUF
    cmp   r4, #0x45
    addeq r6, r6, #64
    ldrbeq r0, [r1, r0]
    beq   tx1
    bl    percent
tx1:
    mov   r4, r6
    mov   r12, #0
tx2: cmp  r0, #10                       @ r12 = tens, r0 = ones
    subhs r0, r0, #10
    addhs r12, r12, #1
    bhs   tx2
tx3: ldrh r1, [r5], #2
    cmp   r1, #0x23
    beq   tx4
    strh  r1, [r6], #2
    cmp   r1, #0x0e
    beq   tx5
    cmp   r1, #0
    bne   tx3
    mov   r0, r4
    pop   {r4, r5, r6, pc}
tx0: push {r4, lr}                      @ the original function
    b     0x499b80
tx4: cmp  r12, #10
    addne r1, r12, #0x30
    moveq r1, #0x31
    strheq r1, [r6], #2
    moveq r1, #0x30
    strheq r1, [r6], #2
    cmpne r12, #0
    strhne r1, [r6], #2
    add   r1, r0, #0x30
    strh  r1, [r6], #2
    b     tx3
tx5: mov  r2, #3                        @ a control code: group, kind, number of bytes, then the values (they may be 0)
tx6: ldrh r1, [r5], #2
    strh  r1, [r6], #2
    subs  r2, r2, #1
    bne   tx6
    lsrs  r2, r1, #1
    beq   tx3
tx7: ldrh r1, [r5], #2
    strh  r1, [r6], #2
    subs  r2, r2, #1
    bne   tx7
    b     tx3
deletefile:                             @ hook at 0x24f400 (file): "Delete Data" in the options empties the file in the normal save and in the Extra save
    push  {r4, r5, r6, lr}
    mov   r4, r0
    ldr   r5, =DIRTY
    bl    emptyfile
    bl    enter                         @ saves the normal file, then reads (or creates) the Extra one
    bl    emptyfile
    bl    leave                         @ saves the Extra file, then reads the normal one again
    pop   {r4, r5, r6, pc}
emptyfile:                              @ r4 = file, r5 = DIRTY
    push  {r3, lr}
    mov   r0, r4
    bl    0x40a6e0
    bl    0x48ace4
    mov   r0, #1
    strb  r0, [r5]
    pop   {r3, pc}
@ ---- lives and stars are kept after leaving the game: two unused bytes of the save slot (0xe9a lives+1, 0 = never stored; 0xe9b stars)
livesload:                              @ replaces "bl 0x44fbf4" (7 lives, 0 stars) where a story session starts; r0 = where to put them
    push  {r4, lr}
    mov   r4, r0
    bl    0x44fbf4
    bl    0x40a700
    add   r0, r0, #0xe00
    ldrb  r1, [r0, #0x9a]
    sub   r2, r1, #1                    @ 0 becomes a huge number: keep the 7 lives
    cmp   r2, #99
    pophi {r4, pc}
    str   r2, [r4, #8]
    ldrb  r1, [r0, #0x9b]
    cmp   r1, #99
    movhi r1, #0
    str   r1, [r4, #0xc]
    pop   {r4, pc}
keep:                                   @ r1 = lives, r2 = stars -> save slot; DIRTY = 1 when they changed
    push  {r3, r4, r5, lr}
    cmp   r1, #99
    movhi r1, #99
    cmp   r2, #99
    movhi r2, #0
    add   r4, r1, #1
    mov   r5, r2
    bl    0x40a700
    add   r0, r0, #0xe00
    ldrb  r1, [r0, #0x9a]
    ldrb  r2, [r0, #0x9b]
    cmp   r1, #0
    moveq r1, #8                        @ never stored = 7 lives, 0 stars
    moveq r2, #0
    cmp   r1, r4
    cmpeq r2, r5
    popeq {r3, r4, r5, pc}
    strb  r4, [r0, #0x9a]
    strb  r5, [r0, #0x9b]
    ldr   r0, =DIRTY
    mov   r1, #1
    strb  r1, [r0]
    pop   {r3, r4, r5, pc}
livesstore:                             @ hook at 0x177410: the story opens its next scene; r1 = session
    push  {r0, r1, r2, r3, r4, lr}
    mov   r4, r1
    ldr   r0, =DUEL
    mov   r1, #0
    strb  r1, [r0]                      @ the extra fights of Area 6 start from the beginning
    ldr   r1, [r4, #0x24]
    ldr   r2, [r4, #0x28]
    ldrb  r0, [r4, #4]                  @ kind of the next scene: 0 = area map, 4 = game over
    cmp   r0, #4
    moveq r1, #7                        @ after a game over the next start has 7 lives and no stars, like the original
    moveq r2, #0
    bl    keep
    ldr   r0, =DIRTY
    ldrb  r0, [r0]
    cmp   r0, #0
    beq   ls_out
    ldrb  r0, [r4, #4]
    cmp   r0, #0
    cmpne r0, #4
    bne   ls_out
    bl    0x40a790                      @ back on the area map (or game over) with other lives/stars: ask the game for its normal autosave
    ldr   r0, =DIRTY                    @ (the game, or "flush" on the way to the menu, carries it out)
    mov   r1, #0
    strb  r1, [r0]
ls_out:
    pop   {r0, r1, r2, r3, r4, lr}
    push  {r4, r5, r6, r7, r8, lr}
    b     0x177414
modechosen:                             @ hook at 0x1aba48: (this, file, kind)
    cmp   r2, #EXTRA_KIND
    bne   mc_go
    push  {r0, r1, r2, lr}
    bl    enter
    pop   {r0, r1, r2, lr}
    mov   r2, #2
mc_go:
    push  {r4, lr}
    b     0x1aba4c
menustart:                              @ hook at 0x156570
    push  {r0, r1, r2, r3, r12, lr}
    bl    leave
    pop   {r0, r1, r2, r3, r12, lr}
    push  {r4, r5, r6, r7, r8, r9, r10, r11, lr}
    b     0x156574
titlestart:                             @ hook at 0x1560d0
    push  {r0, r1, r2, r3, r12, lr}
    bl    leave
    ldr   r0, =EXINFO
    ldrb  r0, [r0, #3]
    cmp   r0, #0
    bne   ts1
    bl    peek
ts1:
    bl    0x40a6c8                      @ from here on the game runs in the chosen language
    ldr   r1, =LANGBYTE
    ldrb  r1, [r0, r1]
    cmp   r1, #2
    moveq r1, #1
    movne r1, #0
    ldr   r0, =LANG
    strb  r1, [r0]
    pop   {r0, r1, r2, r3, r12, lr}
    TITLE_FIRST
    b     0x1560d4
.ltorg
"""
HOOKS = [
    (0x4FD16C, "b", "isex"),
    (0x3E5BD0, "bl", "path"),
    (0x4BF360, "b", "mappath"),
    (0x4BF3CC, "b", "mapkey"),
    (0x4BF738, "b", "screwmap"),
    (0x18AB38, "bl", "resources"),
    (0x1DA704, "bl", "resources"),
    (0x19402C, "b", "afterdrill"),
    (0x194000, "b", "shipdone"),
    (0x1ABA48, "b", "modechosen"),
    (0x156570, "b", "menustart"),
    (0x1560D0, "b", "titlestart"),
    (0x156A28, "bl", "livesload"),
    (0x177410, "b", "livesstore"),
    (0x42B700, "b", "region"),
    (0x42B830, "b", "language"),
    (0x1B273C, "b", "langchosen"),
    (0x24F400, "b", "deletefile"),
    (0x193EB0, "b", "afterhaltmann"),
    (0x643D74, "bl", "stream"),
    (0x24F14C, "b", "percent"),
    (0x499B7C, "b", "titletext"),
]
# The drawing loop for the blocks in view (0x568944) compares the edges of the view as unsigned numbers: when the camera
# looks at a place completely left of or above the room, the edge -1 counts as 4294967295
# and the game never leaves the loop. That happens when a boss is beaten while he flies far outside the arena (the
# camera swings to him). Four jumps take the signed comparison instead: (address, before, after)
SINGLE = [
    (0x568F84, 0x2A000051, 0xAA000051),
    (0x568FA8, 0x2A000042, 0xAA000042),
    (0x5690B4, 0x3AFFFFBC, 0xBAFFFFBC),
    (0x5690CC, 0x3AFFFFB3, 0xBAFFFFB3),
]
CODE = open(paths.PROGRAM, "rb").read()
W = lambda a: struct.unpack_from("<I", CODE, a - 0x100000)[0]
EXPECT = {
    0x24F14C: 0xE92D4010,
    0x499B7C: 0xE92D4010,
    0x193EB0: 0xE2891004,
    0x643D74: 0xEBEC8002,
    0x4FD16C: 0xE92D4070,
    0x3E5BD0: 0xE1A01004,
    0x4BF360: 0xE92D4010,
    0x4BF3CC: 0xE92D4010,
    0x4BF738: 0xE2401C01,
    0x1ABA48: 0xE92D4010,
    0x156570: 0xE92D4FF0,
    0x19402C: 0xE2891004,
    0x194000: 0xE59F20E8,
    0x177410: 0xE92D41F0,
    0x156A28: 0xEB0BE471,
    0x1A32B0: 0xE92D4FF7,
    0x42B700: 0xE92D4010,
    0x42B830: 0xE92D4010,
    0x1B273C: 0xE59F0064,
    0x1B27A8: 0x70A7F0,
    0x24F400: 0xE92D4010,
}


def asm(ks, text, at):
    """assemble; any message from the assembler is an error"""
    import tempfile

    sys.stderr.flush()
    keep = os.dup(2)
    with tempfile.TemporaryFile() as t:
        os.dup2(t.fileno(), 2)
        try:
            code, _ = ks.asm(text, at)
        finally:
            os.dup2(keep, 2)
            os.close(keep)
        t.seek(0)
        msg = t.read().decode("utf-8", "replace").strip()
    if msg or not code:
        raise SystemExit("ASSEMBLER: " + (msg or "no code"))
    return bytes(code)


def build():
    for a, v in EXPECT.items():
        assert W(a) == v, (hex(a), hex(W(a)))
    ks = Ks(KS_ARCH_ARM, KS_MODE_ARM)
    names = [h[2] for h in HOOKS]
    src = SRC.replace("EXTRA_KIND", str(EXTRA_KIND)).replace("LANG_KIND", str(LANG_KIND)).replace("TITLE_FIRST", ".word %#x" % W(0x1560D0))
    src = (
        src.replace("EXINFO+3-FLAG", str(EXINFO + 3 - FLAG))
        .replace("=EXINFO", "=%#x" % EXINFO)
        .replace("=TEXTBUF", "=%#x" % TEXTBUF)
        .replace("=PATTERNS", "=%#x" % PATTERNS)
        .replace("DUEL-FLAG", str(DUEL - FLAG))
        .replace("=DUEL", "=%#x" % DUEL)
        .replace("=FLAG", "=%#x" % FLAG)
        .replace("=PHASE2", "=%#x" % PHASE2)
        .replace("=DIRTY", "=%#x" % DIRTY)
        .replace("=LANGBYTE", "=%#x" % LANGBYTE)
        .replace("=LANG", "=%#x" % LANG)
    )
    src = "\n".join(l.split("@")[0] for l in src.split("\n"))

    def words(b):
        b += bytes(4 - len(b) % 4)
        return "\n".join(".word %#x" % v for v in struct.unpack("<%dI" % (len(b) // 4), b))

    src = re.sub(r"STR16\((.*?)\)", lambda m: "\n" + words(m.group(1).encode("utf-16le") + b"\0\0"), src)
    src = re.sub(r"STR\((.*?)\)", lambda m: "\n" + words(m.group(1).encode()), src)
    assert ".balign" not in src and ".asc" not in src
    global LAST
    LAST = "\n".join(".word %s" % n for n in names) + "\n" + src
    table = "\n".join(".word %s" % n for n in names)
    code = asm(ks, table + "\n" + src, CAVE)
    adr = dict(zip(names, struct.unpack_from("<%dI" % len(names), code)))
    assert len(code) <= CAVE_END - CAVE, len(code)
    data = b"".join(n.encode() + bytes(4 - len(n) % 4) for n in MAPNAMES + NAMES) + bytes(
        4
    )  # each name starts at a multiple of 4; an empty one ends the list
    assert (
        len(data) <= PATTERNS_END - PATTERNS
        and not any(CODE[PATTERNS - 0x100000 : PATTERNS_END - 0x100000])
        and not any(CODE[CAVE - 0x100000 : CAVE_END - 0x100000])
    )
    out = [(CAVE, code), (PATTERNS, data)]
    for a, k, n in HOOKS:
        out.append((a, asm(ks, "%s %#x" % (k, adr[n]), a)))
    for a, v, x in SINGLE:
        assert W(a) == v, (hex(a), hex(W(a)))
        out.append((a, struct.pack("<I", x)))
    return out, adr


def ips(o):
    d = b"PATCH"
    for a, b in sorted(o):
        a -= 0x100000
        assert a != 0x454F46 and a + len(b) <= len(CODE) and len(b) < 65536
        d += struct.pack(">I", a)[1:] + struct.pack(">H", len(b)) + b
    return d + b"EOF"
