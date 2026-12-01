# -*- coding: utf-8 -*-

__author__ = "Austin Hurst"

import klibs
from klibs import P
from klibs.KLExceptions import TrialException
from klibs.KLUtilities import (
    point_pos, deg_to_px, rotate_points, canvas_size_from_points
)
from klibs.KLBoundary import CircleBoundary
from klibs.KLGraphics import fill, flip, blit
from klibs.KLGraphics import KLDraw as kld
from klibs.KLGraphics import NumpySurface as NpS
from klibs.KLTime import CountDown
from klibs.KLText import message, add_text_style
from klibs.KLUserInterface import smart_sleep, ui_request, key_pressed, pump, hide_cursor
from klibs.KLResponseListeners import KeypressListener

from instructions import InstructionSet, InstructionPage, SkipInstructions
from gamepad import gamepad_init, get_controllers, button_pressed, trigger_pressed
from KLGamepad import TriggerListener

# Define equiluminant colours/grey for stimuli
# (From CIELUV wheel w/ 75% luminance & D65 illuminant)
LIGHT_GREY = (185, 185, 185, 255)
RED_L75 = (251, 159, 177, 255)
ORANGE_L75 = (221, 178, 111, 255)


class SimonFlanker(klibs.Experiment):

    def setup(self):

        # If connected, try initializing game controller
        gamepad_init()
        self.gamepad = None
        controllers = get_controllers()
        if len(controllers):
            self.gamepad = controllers[0]
            self.gamepad.initialize()

        # Define stimulus sizes
        self.dot_size = deg_to_px(0.16)
        self.dot_spacing = deg_to_px(0.24, even=True)

        add_text_style('feedback', size='0.6deg', color=ORANGE_L75)
        add_text_style('feedback_err', size='0.6deg', color=RED_L75)
        add_text_style('err', size='0.5deg', color=RED_L75)
        add_text_style('stats', line_space=2.5)

        # Define stimulus layout
        clock_radius = deg_to_px(3.2)
        self.clock_pos = {}
        for i in range(12):
            angle = (i + 1) * (360 / 12)
            self.clock_pos[i + 1] = vector_to_pos(P.screen_c, clock_radius, angle)
        self.target_positions = {'up': 12, 'down': 6, 'left': 9, 'right': 3}

        # Initialize gaze boundaries
        self.fixation_bounds = CircleBoundary('fixation', P.screen_c, deg_to_px(2.0))
        self.el.add_boundary(self.fixation_bounds)

        # Pre-generate error messages
        err_txt = {
            'blinked': "Blinked!",
            'looked_away': "Looked Away!",
            'timeout': "Too Slow!",
            'anticipatory': "Too Soon!",
        }
        self.err_msgs = {}
        for err, txt in err_txt.items():
            self.err_msgs[err] = message(txt, style='err')

        # Generate dots for fixation/cue stimuli
        line_h_pts = [(offset, 0) for offset in (-2, -1, 0, 1, 2)]
        self.cue_pts = {
            "fixation": line_h_pts + [(0, 2), (0, 1), (0, -1), (0, -2)],
            "left": line_h_pts + [(0, 2), (0, -2), (-1, 1), (-1, -1)],
            "right": line_h_pts + [(0, 2), (0, -2), (1, 1), (1, -1)],
        }
        # Generate dots for drift correct stimulus (diamond w/ dot in centre)
        dc_pts = [(0, 0)]
        for offsets in [(2, 0), (1, 1)]:
            x, y = offsets
            dc_pts += [(-x, y), (x, -y), (y, x), (-y, -x)]
        self.cue_pts["drift"] = dc_pts

        # Render all dot grids
        self.dots = {}
        self.dots_col = {}
        for layout, dots in self.cue_pts.items():
            self.dots[layout] = dot_grid(
                dots, self.dot_size, self.dot_spacing, LIGHT_GREY
            )
            self.dots_col[layout] = dot_grid(
                dots, self.dot_size, self.dot_spacing, ORANGE_L75
            )
        self.dots_col["neutral"] = dot_grid(
            self.cue_pts["fixation"], self.dot_size, self.dot_spacing, ORANGE_L75, 45
        )

        # Set up Response Collector to get keypress responses
        if self.gamepad:
            print("Using gamepad")
            self.resp_listener = TriggerListener(
                mapping = {'Left': 'left', 'Right': 'right'},
                gamepad = self.gamepad,
                threshold = 0.5,
                timeout = 1.0,
                loop_callback = self.ensure_fixation
            )
        else:
            print("Using keyboard")
            self.resp_listener = KeypressListener(
                keymap = {'z': 'left', '/': 'right'},
                timeout = 1.0,
                loop_callback = self.ensure_fixation
            )

        # Initialize high score list for each block type / performance metric
        self.high_scores = {
            'simon': {'rt': None, 'acc': None},
            'flanker': {'rt': None, 'acc': None},
        }
        self.task_tutorial()


    def block(self):

        # At the end of each block, show stats on task performance
        if P.block_number > 1:
            self.show_block_stats(P.block_number - 1)

        # Show block start screen
        block_txt = "Block {} of {}".format(P.block_number, P.blocks_per_experiment)
        if self.block_label == "simon":
            desc = "In this block, targets can appear at any one of the four locations."
        else:
            desc = "In this block, targets will be surrounded by distractor arrows."
        header = message(block_txt + "\n\n" + desc, align = 'center')
        next_msg = message("Press any button to begin.")
        for i in range(2):
            fill()
            blit(self.dots_col['fixation'], 5, P.screen_c)
            self.draw_clock()
            blit(header, 8, (P.screen_c[0], P.screen_y * 0.1))
            # Wait 1 second before showing 'begin' message
            if i == 0:
                flip()
                smart_sleep(1000)
            else:
                blit(next_msg, 5, (P.screen_c[0], P.screen_y * 0.8))
                flip()
                wait_for_input()


    def trial_prep(self):

        # Determine the target and flanker stimui for the current trial
        self.err = None
        self.target_shape = self.dots_col[self.target_type]
        self.flanker_shape = None
        if self.flanker_type == "congruent":
            self.flanker_shape = self.dots_col[self.target_type]
        elif self.flanker_type == "incongruent":
            shape = "left" if self.target_type == "right" else "right"
            self.flanker_shape = self.dots_col[shape]
        elif self.flanker_type == "neutral":
            self.flanker_shape = self.dots_col["neutral"]

        # Do drift correct before starting the trial
        fill()
        blit(self.dots_col['drift'], 5, P.screen_c)
        self.draw_clock()
        flip()
        self.el.drift_correct(draw_target=False)


    def trial(self):
        
        # Draw fixation stimuli and wait for cue onset
        fixation_period = CountDown(1.0, start=False)
        fill()
        blit(self.dots_col['fixation'], 5, P.screen_c)
        self.draw_clock()
        flip()
        fixation_period.start()
        self.el.write("trial_start " + self.trial_str)

        # If participant looks away/blinks/responds pre-cue, show feedback
        # and recycle the trial
        while fixation_period.counting():
            err = self.ensure_fixation()
            q = pump()
            if key_pressed(queue=q) or trigger_pressed(q):
                err = "anticipatory"
            if err:
                self.el.write("recycled ({})".format(err))
                self.show_err(err)
                raise TrialException("recycled")

        # After fixation period, present cue and wait for a response
        fill()
        blit(self.dots_col['fixation'], 5, P.screen_c)
        self.draw_clock(self.target_loc, self.target_shape, self.flanker_shape)
        flip()
        self.el.write("target_on " + self.trial_str)
        resp, rt = self.resp_listener.collect()

        # Once a response is made (or not), log it to the tracker and prepare
        # trial-end feedback for presentation
        if rt > 0:
            self.el.write("response " + self.trial_str)
            accuracy = 1 if resp == self.target_type else 0
            style = 'feedback' if accuracy == 1 else 'feedback_err'
            feedback = message(str(int(rt)).zfill(3), style=style)    
        else:
            if not self.err:
                self.err = "timeout"
            self.el.write(self.err + " " + self.trial_str)
            accuracy = "NA"
            feedback = self.err_msgs[self.err]

        # If a response was made and no error occurred, wait 800 ms before presenting
        # feedback to avoid interfering with post-response pupil size
        if not self.err:
            fill()
            blit(self.dots_col['fixation'], 5, P.screen_c)
            self.draw_clock(self.target_loc, self.target_shape, self.flanker_shape)
            flip()
            delay_period = CountDown(0.8)
            while delay_period.counting():
                ui_request()
                # If participant blinks or looks away during post-response interval,
                # flag and present error feedback immediately!
                self.err = self.ensure_fixation()
                if self.err:
                    self.el.write(self.err + " " + self.trial_str)
                    feedback = self.err_msgs[self.err]
                    break

        # Present feedback to participant before the end of the trial
        fill()
        blit(feedback, 5, P.screen_c)
        self.draw_clock(self.target_loc, self.target_shape, self.flanker_shape)
        flip()
        self.el.write("feedback " + self.trial_str)
        feedback_period = CountDown(1.5 if self.err else 1.0)
        while feedback_period.counting():
            ui_request()

        return {
            "block_num": P.block_number,
            "trial_num": P.trial_number,
            "trial_type": self.block_label,
            "target_loc": self.target_loc,
            "target_type": self.target_type,
            "flanker_type": self.flanker_type,
            "response": resp,
            "rt": rt,
            "accuracy": accuracy,
            "err": self.err if self.err else "NA",
        }


    def clean_up(self):
        txt = "You're all done!\n\nPress any key to exit the experiment."
        fill()
        message(txt, location=P.screen_c)
        flip()
        smart_sleep(200)
        wait_for_input()
        if self.el.eyelink:
            fill()
            message("Transferring EyeLink data, please wait...", location=P.screen_c)
            flip()


    def get_demo_stim(self):
        # Inline function to help generate demo stimulus layouts
        def generate_stim(overrides={}, simon=False):
            highlights = (12, 3, 6, 9) if simon else (11, 12, 1, 5, 6, 7)
            out = []
            for pos, loc in self.clock_pos.items():
                shape = overrides[pos] if pos in overrides.keys() else "fixation"
                stim = self.dots_col[shape] if pos in highlights else self.dots[shape]
                out.append((stim, loc))
            return out
        # Actually generate demo stimuli
        stim = {
            "fixation_s": generate_stim(simon=True),
            "target_up_s": generate_stim({12: "left"}, simon=True),
            "target_down_s": generate_stim({6: "right"}, simon=True),
            "target_left_s": generate_stim({9: "left"}, simon=True),
            "target_simon_s": generate_stim({9: "right"}, simon=True),
            "fixation_f": generate_stim(simon=False),
            "target_up_f": generate_stim({11: "left", 12: "left", 1: "left"}),
            "target_inc_f": generate_stim({11: "left", 12: "right", 1: "left"}),
            "target_down_f": generate_stim({5: "left", 6: "right", 7: "left"}),
        }
        return stim


    def task_tutorial(self):
        stim = self.get_demo_stim()
        fixation = [(self.dots_col["fixation"], P.screen_c)]
        drift_correct = [(self.dots_col["drift"], P.screen_c)]
        feedback = message("492", style='feedback')
        feedback_err = message("367", style='feedback_err')
        p1 = InstructionPage(
            "Welcome to the experiment! These instructions will help explain the task.",
            stim["fixation_s"] + fixation,
        )
        p2 = InstructionPage(
            ("Each trial begins with a ring of shapes made up of dots."),
            stim["fixation_s"] + fixation,
        )
        p3 = InstructionPage(
            ("After a brief delay, one of the highlighted shapes will turn into\n"
             "an arrow pointing left or right."),
            stim["target_up_s"] + fixation,
        )
        p4 = InstructionPage(
            ("Your job will be to quickly detect the arrow and report which way it "
            "is pointing\nby squeezing the left or right trigger on the controller."),
            stim["target_up_s"] + fixation,
        )
        p5 = InstructionPage(
            ("Importantly, you will need to do this while keeping your eyes on the\n"
            "middle shape, using *only your peripheral vision* to detect the arrows!"),
            stim["target_down_s"] + fixation,
        )
        p6 = InstructionPage(
            ("Once you make a response, you will be shown your reaction time\n"
             "(in milliseconds) after a brief delay."),
            stim["target_down_s"] + [(feedback, P.screen_c)],
        )
        p7 = InstructionPage(
            ("If you respond incorrectly, the reaction time will be in red.\n"
             "Try to avoid making too many mistakes!"),
            stim["target_down_s"] + [(feedback_err, P.screen_c)],
        )
        p8 = InstructionPage(
            ("Additionally, because we are recording pupil size, please try not to blink\n"
            "during the trials. It may help to blink deliberately before each trial starts."),
            stim["fixation_s"] + fixation,
        )
        p9 = InstructionPage(
            ("Before every trial, you will see a diamond in the middle of the screen.\n"
            "Please look directly at the diamond and press the A button to start the trial."),
            stim["fixation_s"] + drift_correct,
        )
        p10 = InstructionPage(
            ("The trial will not start unless you are looking directly at the diamond.\n"
            "If a trial fails to start repeatedly, please let the researcher know!"),
            stim["fixation_s"] + drift_correct,
        )
        p11 = InstructionPage(
            ("In this experiment, there are two types of trials:\n"
            "4-Location trials and Distractor trials."),
            stim["fixation_f"] + drift_correct,
        )
        p11 = InstructionPage(
            ("In this experiment, there are two types of trials:\n"
            "4-Location trials and Distractor trials."),
            stim["fixation_f"] + drift_correct,
        )
        p12 = InstructionPage(
            ("On 4-Location trials, target arrows are equally likely to appear\n"
            "at the top, bottom, left, or right locations."),
            stim["target_left_s"] + drift_correct,
        )
        p13 = InstructionPage(
            ("Note that the location of the arrow and the direction of the arrow may not\n"
            "always match! Please try to focus only on the *direction* of the arrow."),
            stim["target_simon_s"] + drift_correct,
        )
        p14 = InstructionPage(
            ("On Distractor trials, target arrows will only appear at the top or "
            "bottom\nand will always appear with *distractor arrows* on either side."),
            stim["target_up_f"] + drift_correct,
        )
        p15 = InstructionPage(
            ("The distractor arrows will not always point the same way\n"
            "as the target arrow. Do your best to ignore them!"),
            stim["target_inc_f"] + drift_correct,
        )
        instructions = InstructionSet(
            [p1, p2, p3, p4, p5, p6, p7, p8, p9, p10, p11, p12, p13, p14, p15],
            self.gamepad, msg_y = P.screen_y * 0.1
        )
        try:
            instructions.run()
        except SkipInstructions:
            pass

    def draw_clock(self, target_loc=None, target_shape=None, flanker_shape=None):
        # Draw the full 12 stimulus array based on the trial type/factors
        if self.block_label == "simon":
            highlights = (12, 3, 6, 9)
        else:
            highlights = (11, 12, 1, 5, 6, 7)
        if target_loc:
            target_pos = self.target_positions[target_loc]
            flanker_locs = [(target_pos - 1) % 12, (target_pos + 1) % 12]
        else:
            target_pos = -1
            flanker_locs = []
        for pos, loc in self.clock_pos.items():
            if pos in highlights:
                shape = self.dots_col["fixation"]
            else:
                shape = self.dots["fixation"]
            if pos == target_pos:
                shape = target_shape
            elif pos in flanker_locs:
                if flanker_shape is not None:
                    shape = flanker_shape
            blit(shape, 5, loc)

    def ensure_fixation(self):
        # Check for blinks or saccades away from fixation
        err = None
        events = self.el.get_event_queue()
        for e in events:
            if e.type == klibs.SACCADE_END:
                if not e.end_gaze in self.fixation_bounds:
                    err = "looked_away"
                    break
            elif e.type in (klibs.BLINK_START, klibs.BLINK_END):
                err = "blinked"
                break
        if err:
            self.err = err
        return err

    def show_err(self, err, duration=1500):
        fill()
        blit(self.err_msgs[err], 5, P.screen_c)
        self.draw_clock()
        flip()
        smart_sleep(duration)

    def show_block_stats(self, block):
        # Retrieve current block stats and high scores
        stats = get_block_summary(self.db, block)
        high_scores = self.high_scores[self.block_label]
        # Pre-render block summary messages
        header = message("Block complete! Please take a short break.")
        rt_txt = "Average Reaction Time: {} ms".format(round(stats['rt']))
        acc_txt = "Overall Accuracy: {:.1f}%".format(stats['acc'])
        stats_msg = message(rt_txt + "\n" + acc_txt, align='center', style='stats')
        pb_txt = "N/A"
        if high_scores['rt']:
            pb_txt = "{} ms / {:.1f}%".format(high_scores['rt'], high_scores['acc'])
        pb_msg = message("(Previous Best: {})".format(pb_txt))
        continue_msg = message("When you're ready, press any button to continue.")
        # Update high scores
        if high_scores['rt']:
            if round(stats['rt']) < high_scores['rt']:
                high_scores['rt'] = round(stats['rt'])
            if stats['acc'] > high_scores['acc']:
                high_scores['acc'] = stats['acc']
        else:
            high_scores['rt'] = round(stats['rt'])
            high_scores['acc'] = stats['acc']
        # Initialize layout
        cx = P.screen_c[0]
        y_stats = int(P.screen_y * 0.35)
        y_pb = y_stats + stats_msg.height + pb_msg.height
        y_bkg = y_stats - pb_msg.height
        bg_height = (y_pb - y_stats) + pb_msg.height * 3
        bkg = RoundedRectangle(stats_msg.width * 1.4, bg_height, fill=(80, 80, 80))
        # Present block stats
        for i in range(2):
            fill()
            blit(header, 5, (cx, int(P.screen_y * 0.2)))
            blit(bkg, 8, (cx, y_bkg))
            blit(stats_msg, 8, (cx, y_stats))
            blit(pb_msg, 8, (cx, y_pb))
            if i == 0:
                # Wait 1 second before showing 'continue' message
                flip()
                smart_sleep(1000)
            else:
                blit(continue_msg, 5, (cx, int(P.screen_y * 0.7)))
                flip()
                wait_for_input()

    @property
    def trial_str(self):
        # String containing the block/trial to use as a suffix for EDF messages
        return "b{} t{}".format(P.block_number, P.trial_number)



def wait_for_input():
    # Waits for the participant to press a key or a controller button
    while True:
        q = pump()
        if key_pressed(queue=q) or button_pressed(q):
            break


def get_block_summary(db, block):
    # Retrieves and summarizes task performance stats for a given block
    cols = ["accuracy", "rt", "err"]
    where = {"participant_id": P.p_id, "block_num": block}
    trials = db.select("trials", cols, where)
    # Get accuracy/rt values for non-error trials
    info = {'err': [], 'rt': [], 'acc': []}
    for t in trials:
        err = t[-1] != "NA"
        info['err'].append(int(err))
        if not err:
            accuracy = int(t[0])
            info['acc'].append(accuracy)
            if accuracy:
                rt = t[1]
                info['rt'].append(rt)
    # Summarize error rate/ mean accuracy / mean rt for the block
    summ = {
        'err': sum(info['err']) / len(info['err']) * 100,
        'acc': sum(info['acc']) / len(info['acc']) * 100,
        'rt': (sum(info['rt']) / len(info['rt'])) if len(info['rt']) else -1
    }
    return summ


def dot_grid(points, diameter, spacing, color, rotation=0):
    # Determine canvas size
    x_max, y_max = (0, 0)
    for x, y in points:
        x_max = abs(x) if abs(x) > x_max else x_max
        y_max = abs(y) if abs(y) > y_max else y_max
    surf_w = (x_max * 2) * spacing + diameter
    surf_h = (y_max * 2) * spacing + diameter

    # Render point and surface
    pt = kld.Ellipse(diameter, fill=color)
    surf = NpS(width=surf_w, height=surf_h)

    # Generate (and rotate) points
    pts = [(x * spacing, y * spacing) for x, y in points]
    pts = rotate_points(pts, (0, 0), rotation)

    # Draw points on surface
    sc_x, sc_y = surf.surface_c
    for x, y in pts:
        loc = (sc_x + x, sc_y + y)
        surf.blit(pt, 5, loc, blend=False)
    
    return surf.render()


def vector_to_pos(origin, amplitude, angle):
    # Gets the (x,y) coords of a vector's endpoint given its origin/angle/length
    # (0 degrees is directly up, 90 deg. is directly right, etc.)
    return point_pos(origin, amplitude, angle, rotation=-90, clockwise=True)



class RoundedRectangle(kld.Drawbject):
    """Creates a rectangle with rounded edges.

    """
    def __init__(self, width, height=None, radius=0.25, stroke=None, fill=None):
        if not height:
            height = width
        self.radius = radius
        super(RoundedRectangle, self).__init__(width, height, stroke, fill)

    def draw(self):
        surf_cx = self.surface_width / 2.0
        surf_cy = self.surface_height / 2.0
        x1 = surf_cx - (self._shape_width / 2.0 + self.stroke_offset)
        y1 = surf_cy - (self._shape_height / 2.0 + self.stroke_offset)
        x2 = surf_cx + (self._shape_width / 2.0 + self.stroke_offset)
        y2 = surf_cy + (self._shape_height / 2.0 + self.stroke_offset)
        stroke = self.stroke._pen if self.stroke else None
        r = self.radius * (self._shape_height / 2)
        self.surface.rounded_rectangle([x1, y1, x2, y2], r, stroke, self._fill)
        self.surface.flush()
        return self.canvas
