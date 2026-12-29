# Fixing jitter in TF2 POV demos

If your POV demo stutters even when you render it at a fixed frame rate, the fault may be inside the demo file. It can be repaired. This script makes a smooth copy of your demo, and in our test it removed every stall and sudden jump in the camera's horizontal movement.

It repairs the timing of the movement you recorded. It does not blur it or smooth it over. We have recorded four POV demos in TF2 with it so far, so treat it as a strong lead, not a cure for every demo.

The same guide is also [available as a web page](https://claude.ai/artifact/ScZhtqCiWprwct8SiQUrNR).

## Before and after

The original is on the left and the repaired demo is on the right, both at normal speed.

- [Running and turning](clips/running.mp4)
- [A demo recorded while the player's game was running slowly](clips/slow-game.mp4)
- [First-person arms during a weapon switch](clips/weapon-switch.mp4)

## Does your demo have this problem?

- Your own view stalls and lurches, most visibly when you run in a straight line.
- It still happens when you render with `host_framerate` or HLAE, and a higher frame rate does not help.
- It is a POV demo, recorded with `record` or by TF2's automatic demo recording. For SourceTV demos, see the note near the end.

## Repair your demo

You don't need to know any Python. These steps are for Windows, and you only do the setup once. Your original demo is never changed.

### One-time setup

1. **Install Python.** Download it from [python.org/downloads](https://www.python.org/downloads/) and run the installer. If you see a box called "Add python.exe to PATH", tick it.
2. **Install NumPy**, a free add-on the script needs. Press the Windows key, type `cmd` and press Enter. Paste the line below into the black window and press Enter. Wait until it says it has finished, then close the window.

```
py -m pip install numpy
```

3. **Download the script.** Open [pov_demo_retime.py](pov_demo_retime.py) and click the download button (an arrow pointing down) above the code. Save it somewhere easy to find, such as your desktop.

### Fix a demo

1. **Find your demo.** It is a `.dem` file, usually in `Steam\steamapps\common\Team Fortress 2\tf` or the `demos` folder inside it.
2. **Drag the demo onto `pov_demo_retime.py` and let go.** A black window opens and the repair starts. Most demos take a few seconds.
3. **Wait for "Done".** The repaired demo appears next to the original, with `_repaired` added to its name. Press Enter to close the window.
4. **Watch it in TF2.** Make sure the repaired demo is in your `tf` folder, open the console and type `playdemo` followed by its name, for example:

```
playdemo mydemo_repaired
```

### If something goes wrong

- **Dragging does nothing, or the wrong program opens:** right-click the script, choose "Open with", pick Python and set it as the default. Then drag the demo again.
- **"NumPy is not installed yet":** do step 2 of the setup again.
- **"py is not recognized":** try `python -m pip install numpy` instead. If that fails too, install Python again.
- **"already exists":** you have repaired this demo before. Delete or rename the old `_repaired` file first.
- **"This is a SourceTV demo":** the script only repairs POV demos. See the note near the end.
- **A black window flashes and disappears:** you may have an old version of the script. Download it again.

### Advanced: repair only part of a demo

You can choose the start and end ticks from a command window. Start about 1,000 ticks before the part you want. The copy ends at the end tick.

```
py pov_demo_retime.py input.dem output.dem 115000 117500
```

Add `--raw` to the end to make a trimmed copy with no repair, so you can record a fair before and after.

### Latest update, 29 December 2026: download the script again

This version is better in several ways:

- **Easier to use.** Drag a demo onto the script and it repairs the whole thing. You no longer need tick numbers.
- **Smoother turning.** Each stored input holds your exact aim, so the script now places your aim by input number. On one demo, the largest sudden change in turning speed fell from 26° to 10° per frame.
- **Smoother first-person arms.** Inputs now land one per tick 97–100% of the time in the four demos we tested. The last version managed as little as 32%.
- **Damaged demos.** A corrupt server clock value is ignored. If the clock restarts, the script stops and tells you where, instead of making a broken demo.
- **Missing movement.** It tells you where nothing was recorded, because movement there is only an estimate.
- **Faster.** A 38-minute demo took about 5 seconds.

If you repaired a demo with an older version, run the new script on the original demo, not on the repaired copy.

## What changed in our test

| 20 seconds at 60 fps, first demo | Original | Repaired |
|---|---|---|
| Stalls | 142 | 0 |
| Sudden forward jumps | 208 | 0 |
| Game time between frames | 1.6–31.7 ms | 16.5–16.7 ms |
| Vertical jolts | 57 | 22 |

Turning measured about the same as before.

Those numbers are from the first version of the script. We tested the newest version on three demos from other players, with no manual changes:

| Original → repaired, at 60 fps | Stalls | Sudden jumps | Freezes in the arm area |
|---|---|---|---|
| Running and fighting, 16 seconds | 79 → 1 | 161 → 0 | 17 → 0 |
| Slow game, 15 seconds | 77 → 0 | 198 → 0 | 60 → 0 |
| Update only every 3–4 ticks, 12 seconds | 12 → 1 | 0 → 0 | 5 → 0 |

Stalls and jumps are horizontal movement only. The remaining vertical jolts are the main thing left to solve. Several line up with what looks like crouching in mid-air, but we have not confirmed that.

## Why POV demos stutter

Our first demo had received the server's updates in steady order, but saved them with uneven tick numbers. Playback then ran two updates at once, followed by a gap. Because the fault is in the file, a higher frame rate cannot remove it.

The script repairs four things:

- **Packet timing.** Each packet's demo tick wobbled by one against the server tick stored inside it. We renumber packets from the server tick.
- **Your position.** It followed the last command the server had acknowledged. When that number repeated, the view stalled; when it skipped one, the view moved twice as far. We place positions back on that command count.
- **Your aim.** The demo stores it twice, as `viewAngles` and `localViewAngles`. Both must be repaired. The second always matched the newest stored input exactly, so we place aim by input number and carry view shake over separately.
- **Your inputs.** They sit between the packets, one per tick. They are numbered without gaps, so we put them back one per tick. If they bunch up, the first-person arms stutter.

## Check that it worked

Do not rely on your eyes alone. HLAE can save the camera position for every frame:

```
mirv_camio export start "C:\path\camera.cam"
mirv_camio export end
```

Compare the distance moved between frames. We counted a stall when a frame moved less than 40% as far as both of its neighbours, and a jump when it moved more than 160% as far as both. Change one thing at a time and record the same ticks each time.

## Recording tips

- **Class configs can change interpolation during a demo.** Ours replaced the values we had set. Print `cl_interp` and `cl_interp_ratio` during the recording, not before it.
- **Fast-forwarding too hard can crash the game.** `demo_timescale 40` worked every time. At 150, TF2 ran out of memory in our one attempt.
- **`demo_gototick` looped in our scripted recordings.** Fast-forwarding from the start was reliable.
- **Stay safe with HLAE.** Always launch with `-insecure`, use it only for demos, and never join a VAC-protected server with it running. Close TF2 completely before you play normally. Work on copies of your demos and back up your `cfg` folder.

## Help test this

We would like results from other POV demos, especially ones from different players and servers. Useful details are the script's printed output, a before and after clip, and whether other players look smoother too. We have not measured other players' movement yet.

## A side note on SourceTV demos

The script is not for SourceTV demos. We found a separate cause of jitter there, in one demo: a scripted camera that moves once per tick. It holds still between ticks while the player keeps moving, so the player appears to snap backwards. There are two ways around it.

### Option 1: keep one frame per tick

TF2 runs at about 66.67 ticks per second. If you capture at 60 fps, the frames drift in and out of step with the camera, and every so often the player snaps. If you keep exactly one frame per tick, every frame catches the camera at the same point in its step.

| Same scripted side camera | Large player jumps between frames |
|---|---|
| 60 fps | 12 of 94 |
| 66.67 fps, one frame per tick | 2 of 104 |
| 133.33 fps, every frame kept | 130 of 209 |
| 133.33 fps, every 2nd frame kept | 1–2 of 104 |

We counted a large jump when the player moved 10 pixels or more sideways between frames, measured at 640×360. At 66.67 fps, the last two came down to 0 of 104 when we also smoothed the camera path and filled in its missing positions.

**A multiple of the tick rate is not enough by itself.** You also have to drop the frames in between. In a shorter test at 466.67 fps (7 × the tick rate), the player snapped 40 times in 40 ticks with every frame kept, and 0 times with every 7th frame kept. At 480 fps, which is not a multiple, keeping every 8th frame still left 4 snaps.

- Set `host_framerate 66.666667` before you record. That is the simplest version.
- For a 60 fps video, play those frames at 60 fps. That runs at 90% speed, so slow the audio to match. Converting to 60 fps at full speed means dropping or blending frames, which can bring uneven motion back.
- This hides the camera's steps; it does not add new camera positions. For smooth slow motion, use option 2.

We measured this on a side-on tracking shot. We also recorded chase, low, overhead and landing shots at 66.67 fps, but did not measure those separately. We have not tested whether it helps POV demos.

### Option 2: use an HLAE camera path

An HLAE camera path works out a new position for every frame, so it works at any frame rate. On the same 40 ticks at 480 fps it had 0 snaps, against 40 for the scripted camera, with `cl_interp` at both 0.015 and 0.030.

- Use HLAE 2.189 or newer. In its Custom Loader, choose `AfxHookSource.dll` from the `x64` folder and `tf_win64.exe`.
- Switch to free camera with `spec_autodirector 0; spec_mode 6`, then use `mirv_campath load` and `mirv_campath enabled 1`.
- If a script generates your path, keep decimal positions. Keyframe time is the server tick × 0.015. The server tick is the demo tick plus an offset that differs per demo; `mirv_campath print` shows the current tick and game time so you can work it out.

Everything here was tested in December 2026 on 64-bit TF2 with HLAE 2.194.0: [github.com/advancedfx/advancedfx](https://github.com/advancedfx/advancedfx)

## License

[MIT](LICENSE)
