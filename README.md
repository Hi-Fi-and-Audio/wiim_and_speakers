# wiim_and_speakers
A Python program which detects a Wiim coming on-line and then switches on active speakers

The program uses the Kasa library to discover and control the power strip.

Rather than pinging the Wiim device, there is a PI Nano connected to the USB power of the Wiim which runs a ping service on a static IP address `101`.

The active speakers are connected as the child devices named `Left`and `Right` of a Kasa power strip at IP address `161`.  (This is a reserved address in DHCP).  

It is assumed that the program will write log files to `/var/log/sonos_and_switchon` (which must exist with the correct ownership and permissions) these are limited to 1MB max size and roll over with 1 backup.

Coded with assistance from Gemini
