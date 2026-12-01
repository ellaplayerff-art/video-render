# shared timeline (scene + audio), 12 fps, 25 s
FPS = 12
END = 300

def F(s):
    return int(round(s * FPS)) + 1

N_PEB = 22
N_RING = 28
N_DOTS = 22
CUT = F(3.0)                                             # close-up -> wide
PEB = [F(3.3) + int(i * 24 / N_PEB) for i in range(N_PEB)]
RING = [F(5.5) + int(i * 54 / N_RING) for i in range(N_RING)]
WALL = F(10.2); WALL_DUR = 12
BAND = F(11.4); DOOR = F(11.9); DOORTOP = F(12.3); WINF = F(12.7); WING = F(13.0); BARS = F(13.2)
CAP_IN = F(13.6); CAP_LAND = F(16.0)
DOTS = [F(16.4) + int(i * 26 / N_DOTS) for i in range(N_DOTS)]
LAMP = F(18.8)
TW_OUT = F(19.6)
NIGHT0 = F(19.2); NIGHT1 = F(20.6); LIGHTS = F(21.0)
EYES = F(20.6)
WALK0 = F(21.2); WALK1 = F(23.0)
