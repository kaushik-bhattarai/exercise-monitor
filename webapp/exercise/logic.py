import time

from .geometry import calculate_angle, midpoint


def update_from_landmarks(state, lm, mp_pose) -> None:
    """
    Updates the given session-like object in place.

    Expected attributes on `state`:
      - exercise (str)
      - counter (float)
      - stage (str)
      - state (dict[str, str]) internal stage machine storage
      - plank_start (float|None)
      - plank_total (float)
    """
    ls = [lm[mp_pose.PoseLandmark.LEFT_SHOULDER.value].x, lm[mp_pose.PoseLandmark.LEFT_SHOULDER.value].y]
    rs = [lm[mp_pose.PoseLandmark.RIGHT_SHOULDER.value].x, lm[mp_pose.PoseLandmark.RIGHT_SHOULDER.value].y]
    le = [lm[mp_pose.PoseLandmark.LEFT_ELBOW.value].x, lm[mp_pose.PoseLandmark.LEFT_ELBOW.value].y]
    re = [lm[mp_pose.PoseLandmark.RIGHT_ELBOW.value].x, lm[mp_pose.PoseLandmark.RIGHT_ELBOW.value].y]
    lw = [lm[mp_pose.PoseLandmark.LEFT_WRIST.value].x, lm[mp_pose.PoseLandmark.LEFT_WRIST.value].y]
    rw = [lm[mp_pose.PoseLandmark.RIGHT_WRIST.value].x, lm[mp_pose.PoseLandmark.RIGHT_WRIST.value].y]
    lh = [lm[mp_pose.PoseLandmark.LEFT_HIP.value].x, lm[mp_pose.PoseLandmark.LEFT_HIP.value].y]
    rh = [lm[mp_pose.PoseLandmark.RIGHT_HIP.value].x, lm[mp_pose.PoseLandmark.RIGHT_HIP.value].y]
    lk = [lm[mp_pose.PoseLandmark.LEFT_KNEE.value].x, lm[mp_pose.PoseLandmark.LEFT_KNEE.value].y]
    rk = [lm[mp_pose.PoseLandmark.RIGHT_KNEE.value].x, lm[mp_pose.PoseLandmark.RIGHT_KNEE.value].y]
    la = [lm[mp_pose.PoseLandmark.LEFT_ANKLE.value].x, lm[mp_pose.PoseLandmark.LEFT_ANKLE.value].y]
    ra = [lm[mp_pose.PoseLandmark.RIGHT_ANKLE.value].x, lm[mp_pose.PoseLandmark.RIGHT_ANKLE.value].y]

    if state.exercise == "curl":
        elbow = calculate_angle(ls, le, lw)
        if elbow > 160:
            state.state["curl"] = "down"
        if elbow < 45 and state.state["curl"] == "down":
            state.state["curl"] = "up"
            state.counter += 1
        state.stage = state.state["curl"]
        return

    if state.exercise == "jumping_jacks":
        shoulder_width = abs(ls[0] - rs[0])
        ankle_dist = abs(la[0] - ra[0])
        arms_up = lw[1] < ls[1] and rw[1] < rs[1]
        arms_down = lw[1] > ls[1] and rw[1] > rs[1]
        legs_apart = ankle_dist > shoulder_width * 1.5
        legs_closed = ankle_dist < shoulder_width * 0.7
        if arms_up and legs_apart:
            state.state["jumping_jacks"] = "open"
        if arms_down and legs_closed and state.state["jumping_jacks"] == "open":
            state.state["jumping_jacks"] = "closed"
            state.counter += 1
        state.stage = state.state["jumping_jacks"]
        return

    if state.exercise == "pushup":
        shoulder = midpoint(ls, rs)
        elbow = midpoint(le, re)
        wrist = midpoint(lw, rw)
        hip = midpoint(lh, rh)
        ankle = midpoint(la, ra)
        elbow_angle = calculate_angle(shoulder, elbow, wrist)
        body_angle = calculate_angle(shoulder, hip, ankle)
        body_straight = body_angle > 150
        if elbow_angle < 90 and body_straight:
            state.state["pushup"] = "down"
        if elbow_angle > 150 and body_straight and state.state["pushup"] == "down":
            state.state["pushup"] = "up"
            state.counter += 1
        state.stage = state.state["pushup"]
        return

    if state.exercise == "pullup":
        avg_elbow = (calculate_angle(ls, le, lw) + calculate_angle(rs, re, rw)) / 2
        wrists_high = lw[1] < ls[1] and rw[1] < rs[1]
        if avg_elbow > 145:
            state.state["pullup"] = "down"
        if avg_elbow < 85 and wrists_high and state.state["pullup"] == "down":
            state.state["pullup"] = "up"
            state.counter += 1
        state.stage = state.state["pullup"]
        return

    if state.exercise == "squat":
        avg_knee = (calculate_angle(lh, lk, la) + calculate_angle(rh, rk, ra)) / 2
        if avg_knee < 95:
            state.state["squat"] = "down"
        if avg_knee > 160 and state.state["squat"] == "down":
            state.state["squat"] = "up"
            state.counter += 1
        state.stage = state.state["squat"]
        return

    if state.exercise == "dips":
        avg_elbow = (calculate_angle(ls, le, lw) + calculate_angle(rs, re, rw)) / 2
        if avg_elbow < 95:
            state.state["dips"] = "down"
        if avg_elbow > 150 and state.state["dips"] == "down":
            state.state["dips"] = "up"
            state.counter += 1
        state.stage = state.state["dips"]
        return

    if state.exercise == "plank":
        shoulder = midpoint(ls, rs)
        hip = midpoint(lh, rh)
        ankle = midpoint(la, ra)
        body_angle = calculate_angle(shoulder, hip, ankle)
        torso_horizontal = abs(shoulder[1] - hip[1]) < 0.15
        in_plank = body_angle > 150 and torso_horizontal
        now = time.time()
        if in_plank:
            if state.plank_start is None:
                state.plank_start = now
            state.counter = state.plank_total + (now - state.plank_start)
            state.stage = "holding"
        else:
            if state.plank_start is not None:
                state.plank_total += now - state.plank_start
                state.plank_start = None
            state.counter = state.plank_total
            state.stage = "break"

