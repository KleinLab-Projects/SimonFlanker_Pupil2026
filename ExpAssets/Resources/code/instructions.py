from klibs import P
from klibs.KLGraphics import fill, blit, flip
from klibs.KLEventQueue import pump
from klibs.KLUserInterface import key_pressed, ui_request, smart_sleep
from klibs.KLUtilities import deg_to_px
from klibs.KLCommunication import message

from gamepad import get_buttons



class SkipInstructions(Exception):
    # Dummy exception for making it easy to skip instructions
    pass



class InstructionPage():

    def __init__(self, msgs, stim_set, duration=2.0, msg_y=None):
        self.msgs = msgs
        self.stimset = stim_set
        self.duration = duration
        self.msg_y = msg_y

    @property
    def data(self):
        return (self.msgs, self.stimset, self.duration, self.msg_y)



class InstructionSet():
    
    def __init__(self, pages, gamepad=None, msg_y=None):
        self.pages = pages
        self.gamepad = gamepad
        self.msg_y = msg_y

    def run(self):
        num_pages = len(self.pages)
        progress = 0

        idx = 0
        while idx < num_pages:

            msgs, stimset, duration, msg_y = self.pages[idx].data
            if not msg_y:
                msg_y = self.msg_y
            if idx < progress:
                duration = 0
            elif idx > progress:
                progress = idx
            show_demo_text(msgs, stimset, duration, msg_y)

            while True:
                if self.gamepad:
                    self.gamepad.update()
                q = pump()
                ui_request(queue=q)
                # Allow skipping instructions with Esc in devmode
                if P.development_mode:
                    if key_pressed('Escape', queue=q):
                        raise SkipInstructions
                # If gamepad connected, check it for input
                if self.gamepad:
                    buttons = get_buttons(q)
                    if len(buttons):
                        b = buttons[0]
                        if b.name == 'b':
                            idx += 1
                            break
                        elif b.name == 'x' and idx > 0:
                            idx -= 1
                            break
                # Otherwise, check keyboard for input
                elif key_pressed('Backspace', queue=q) or key_pressed('Left', queue=q):
                    idx -= 1
                    break
                elif key_pressed(queue=q):
                    idx += 1
                    break



def show_demo_text(msgs, stim_set, duration=2.0, msg_y=None):

    msg_x = int(P.screen_x / 2)
    msg_y = int(P.screen_y * 0.25) if msg_y is None else msg_y
    half_space = deg_to_px(0.5)

    fill()
    if not isinstance(msgs, list):
        msgs = [msgs]
    for msg in msgs:
        txt = message(msg, align="center")
        blit(txt, 8, (msg_x, msg_y))
        msg_y += txt.height + half_space

    for x in stim_set:
        # If background stimulus has blit() method, use that to draw it
        if hasattr(x, 'blit'):
            x.blit()
        else:
            stim, locs = x
            if not isinstance(locs, list):
                locs = [locs]
            for loc in locs:
                blit(stim, 5, loc)
    flip()
    if duration > 0:
        duration_ms = 500 if P.development_mode else duration * 1000
        smart_sleep(duration_ms)
