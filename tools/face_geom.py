"""Foxhole face geometry, shared by the print (face_paint.py), the 3D bake (render_pedal.py) and the skin (make_skin.py).
No dependencies.

Positions are in "face pixels": the flat 0.1.x face, whose box ran from (PED_X0, PED_Y0) for PED_PX_W x PED_PX_H
(measured off briefs/Foxhole-ref/photo_front.jpg, 740 x 1386 photo px scaled to 616 high), so the print keeps its
layout. Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's
centre.
"""
PED_X0, PED_Y0 = 30, 6
PED_PX_W, PED_PX_H = 329, 616
PED_W = 3.40                            # inches across
UNIT = PED_W / PED_PX_W                 # inches per face pixel
PED_L = PED_PX_H * UNIT                 # 6.37 deep
PED_H = 1.30                            # box height
CORNER = 22 * UNIT                      # corner radius

KX = (88, 189, 290)                     # knob columns A / B / C
KY = (94, 216)                          # knob rows
KNOB_R = 33.0                           # the knob's widest radius
KNOB_H = 0.50                           # knob height, inches
# name -> (x, y)
KNOBS = {"Size": (KX[0], KY[0]), "Duration": (KX[1], KY[0]), "Pitch Mode": (KX[2], KY[0]),
         "Preamp": (KX[0], KY[1]), "Mix": (KX[1], KY[1]), "Threshold": (KX[2], KY[1])}

CLIP_LED = (68, 300)
SKULL_X = 198                           # the fox skull's axis (lined up with the stomp)
EYE_Y = 446
EYE_LED = (SKULL_X - 40, EYE_Y)
LEDS = {"clip": CLIP_LED, "eye": EYE_LED}
LED_R = 7.6                             # lens radius
STOMP = (198, 546)
NUT_R = 40.0                            # footswitch hex nut, centre to corner

BORDER = (54, 35, 335, 602)             # the inset sky-blue line
CHANNEL_X, CHANNEL_Y = 101, 464         # the maker's-mark channel along the lower left
MARK_LEN = 114                          # the Greasy.wtf mark, reading down the channel

JACKS = ((1, 304), (1, 430), (-1, 430))  # (side, face y)


def model_xy(x, y):
    """Face pixels -> inches on the box top."""
    return ((x - PED_X0) - PED_PX_W / 2.0) * UNIT, (PED_PX_H / 2.0 - (y - PED_Y0)) * UNIT
