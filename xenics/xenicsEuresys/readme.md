# Euresys framegrabber

Serial port is implemnted through euresys provided clseremc.dll  Needs to be in same directory as code.

right now, testgrap.cpp is the main C code
buildEuresys.py builds the python library...  Need to call
python buildEuresys.py to build it.  

Alternatively, we do not need to buildEuresys.py to a python library.  It can be built into a dll and we can call functions from that dll.  It is 2 lines of code change to operate in this mode.  The dll will have all the functions needed to call the framegraber directly from c or c++ code.  

CFFI does not like C++ code, and uses C compiler as default, I try to avoid C++ because the code gets to messy for most simple things..  There is another python library similar to CFFI that works for C++ files.

EuresysCamera.py exposes the functions needed for the cameraGUI.py that are needed for the gui to work.