import queue
import random

import numpy as np
import scipy.signal as sgn
import sounddevice as sd

import pygame as pg


#konstante
Fs = 44100
kanali = 1
blocksize = 4096
A1 = 440
toni = ["A", "Ais", "H", "C", "Cis", "D", "Dis", "E", "F", "Fis", "G", "Gis"]
#uporabi ameriški način za določanje tonov -> a1 je v bistvu a4, bo lazje za definirat katere tone smo izracunali

sig = queue.Queue()

#callback funkcija
def callback(novVzorec, blocksize, cas, status):
    #tu zajames signal in ga shranis v vrsto
    if status:
        print(status)

    sig.put(novVzorec[:, 0].copy())# [:, 0] to naredi da izpise samo prvi stolpec

#funkcija, ki naredi zajet signal primeren za obdelovanje
def obdelavaSignala(vzorec, Fs):
    #čebiševo okno za odstranitev vseh "nepotrebnih" frekvenc
    okno = sgn.windows.chebwin(len(vzorec), at=80)
    vzorec_okno = vzorec * okno
    if np.max(np.abs(vzorec_okno)) > 0:
        vzorec_okno = vzorec_okno / np.max(np.abs(vzorec_okno))
    avtokorelacija = np.correlate(vzorec_okno, vzorec_okno, mode="full")
    premiki = sgn.correlation_lags(len(vzorec_okno), len(vzorec_okno))

    #vzemi samo pozitivni del, ker ti avtokorelacija in premiki ubistvu podat teko negativen kot pozitiven del
    s = len(avtokorelacija) // 2
    avtokorelacija = avtokorelacija[s:] #torej uzames od sredine naprej
    premiki = premiki[s:]

    minZamik = int(Fs / 400)
    maxZamik = int(Fs / 200)


    #najdi max vrednost, ki ni na 0, ker tisti ni uporaben in pol od tistega do naslednjega zamik uzami in bi moglu prit pravilno
    max1 = -1000
    indexAk = -1000
    for i in range(minZamik, min(maxZamik, len(avtokorelacija))): #primerjaj če je dolžina avtokorelacije manjša od maxZamika, in potem vzame range od min zamika do tiste vrednosti
        if avtokorelacija[i] > max1:
            max1 = avtokorelacija[i]
            indexAk = i


    zamik = premiki[indexAk]
    zajetTon = Fs / zamik
    return zajetTon
    #najdi zamik -> to je pol dejansko ton ki ga iscem


#izracun frekvence tona
def izracunTona(zajetTon):
    n = 12 * np.log2(zajetTon/A1) #formula za izračun intervala med našim tonom in a1
    interval = int(np.round(n)) #int, ker modulo rabi celo število
    imeTona = toni[interval % 12] + str(4 + (interval + 9) // 12) #modulo 12 ker je v oktavi 12 poltonov, ki se na oktavo ponovijo,
    # del od + naprej, sem našla na URL: https://www.chciken.com/digital/signal/processing/2020/05/13/guitar-tuner.html
    frekvencaTona = A1 * 2 ** (interval/12) #izracun tona, kateremu smo v zajetTon najblizje
    return imeTona, frekvencaTona


#zajem zvoka in gui

print("Zajem zvoka poteka")
zvok = sd.InputStream(samplerate=Fs, channels=kanali, dtype="float32", callback=callback, blocksize=blocksize)
zvok.start()
pg.init()
pg.font.init()
font = pg.font.SysFont("Calibri", 48)
fontKrog = pg.font.SysFont("Calibri", 96)
screen = pg.display.set_mode((1280, 720))
clock = pg.time.Clock()
running = True
dt = 0
zajetTon = None
imeTona = None
frekvencaTona = None
prag_glasnosti = 0.005
toniZaZapet = ["G3", "A3", "H3", "C4", "D4", "E4", "F4", "G4"]
izbrani_ton = random.choice(toniZaZapet)
izbranTon = "Zapoj ton: " + izbrani_ton

start = None
drziTon = 1000 #ms

startZeleni = None
drziZeleni = 1000 #ms
barva_kroga = "dark grey"

try:
    while running:
        trenutni_cas = pg.time.get_ticks()

        for event in pg.event.get():
            if event.type == pg.QUIT:
                running = False

        if startZeleni is None:
            vzorec_najnovejsi = None
            while True:
                try:
                    vzorec_najnovejsi = sig.get_nowait()
                except queue.Empty:
                    break

            if vzorec_najnovejsi is not None:
                if np.max(np.abs(vzorec_najnovejsi)) > prag_glasnosti:
                    zajetTon = obdelavaSignala(vzorec_najnovejsi, Fs)
                    imeTona, frekvencaTona = izracunTona(zajetTon)
                else:
                    zajetTon = None
                    imeTona = None

            if imeTona == izbrani_ton:
                if start is None:
                    start = trenutni_cas
                elif trenutni_cas - start >= drziTon:
                    barva_kroga = "green"
                    startZeleni = trenutni_cas
                    start = None
            else:
                start = None
                barva_kroga = "dark grey"
        else:
            if trenutni_cas - startZeleni >= drziZeleni:
                izbrani_ton = random.choice(toniZaZapet)
                izbranTon = "Zapoj ton: " + izbrani_ton
                barva_kroga = ("dark grey")
                imeTona = None
                startZeleni = None

        screen.fill("light grey")
        pg.display.set_caption("Zadrži ton")
        pg.draw.circle(screen, barva_kroga,pg.Vector2(screen.get_width() / 2, screen.get_height() / 2 -100), 200)

        if imeTona is not None:
            besedilo_ton = fontKrog.render(imeTona, True, (0, 0, 0))
            ton_pos = besedilo_ton.get_rect(center=(screen.get_width() / 2, screen.get_height() / 2 -100))
            screen.blit(besedilo_ton, ton_pos)

        iTon = font.render(izbranTon, True, (0, 0, 0))
        screen.blit(iTon, (screen.get_width()/2 - 110, screen.get_height() - 200))

        pg.display.flip()
        clock.tick(60)
except KeyboardInterrupt:
    zvok.stop()
