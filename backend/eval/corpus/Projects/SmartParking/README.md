# Smart parking

Shows drivers which slots are free before they enter the parking area.

An ultrasonic sensor above each slot measures the distance to the nearest object. An ESP32 board sends the reading over MQTT every five seconds. The server marks a slot as occupied after three matching readings, which stops a person walking past from flipping the state.

Setup: flash the firmware, set the Wi-Fi name in config.h, start the broker, then run the dashboard.
