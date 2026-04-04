# Button Coder

The project is to let a very intelligent creature to code a webpage with limited amount of buttons.

## Architect Spec

* Server runs inside container
* ESP32-CAM board to monitor the creature
* ESP32-CAM will be always running and hosting video recordings.
* Server logic can be learnt from ../cat-speaker
* When a button is pressed, actions will be run.
  - An audio file will be played.
  - Recording session will start or continue depending on instructions below.
  - a prompt will be sent to opencode server to write code with it.
  - The prompt asks the AI to interpret what the creature means and write codes accordingly.
  - each prompt will have one separate session in opencode.
  - The prompts will be stored in a queue and send to opencode one by one in serial.
* Button pressing events will be recorded as sessions.
  - When the first button is pressed, a session starts.
  - A video clip from ESP32-CAM will be saved to a folder named with the session (date with YMDHms) in server's workspace. The video clip should start from 10 seconds before the first button is pressed. The video clip ends when the session ends.
  - The session ends in 30 seconds after the last button is pressed.
  - The interaction (sent messages and received response) towards opencode during the time should be recorded and saved in the same folder.
  - The webpage being coded should also be recorded (recommend a way how to record the webpage). So the change to the webpage during the session is visible. The webpage recording should start the same time as the video clip.
* config for the server should be stored in a separate file with toml syntax.
* The server should have a dashboard webpage to show these:
  - use `https://github.com/anthropics/claude-code/tree/main/plugins/frontend-design skill for frontend` design.
  - The dashboard should show live stream from the ESP32-CAM
  - The dashboard should show each event sessions with its video clip, the opencode's record and how the webpage being coded look like during that time.
  - For each session in the dashboard, compose the video clip, the opencode's record and the webpage's record to a single Remotion Video. Webpage fills the video, upper left corner is the ESP32-CAM's video clip, bottom right corner is the opencode's interaction. The Remotion Video should be played with Remotion Player.

## ESP32-CAM

The project should include scripts to flash the board so that it can be used for monitoring. It should connect to Wifi so that the server can pull
