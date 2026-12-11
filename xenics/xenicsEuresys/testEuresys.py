import time
from _euresys import ffi, lib
import numpy as np 
import matplotlib.pylab as ply

lib.initDriver()

handle = ffi.new("MCHANDLE*")

sts = lib.OpenSerial(0,b"COM2")
print('serial stst',sts)

lib.OpenChannelSingle(handle,0,b"F03C\x00")

tThr = ffi.new("tThr**") #MAKE A POINTER to stuff <--- we could actually do all this internally...
lib.PrepareSingleChannel(handle[0],tThr)

lib.startAQ(tThr[0],100) #Start AQ with xx buffers.
lib.status(tThr[0])
time.sleep(10)
lib.status(tThr[0])

# pBlock = ffi.new("void*") #MAKE A POINTER to stuff
# plTimeStamps = ffi.new("long long*") #MAKE A POINTER to stuff
# fFrameCounters = ffi.new("int*") #MAKE A POINTER to stuff

frames = 10
buffer = np.empty( (frames, tThr[0].height,tThr[0].width),dtype=np.uint16) 
timestamps = np.empty( (frames),dtype=np.int64)            
framecounters = np.empty( (frames),dtype=np.int32) 

lib.grabFromBufferAsync(tThr[0], ffi.from_buffer(buffer), ffi.from_buffer(timestamps), ffi.from_buffer(framecounters), frames,  1)
print(timestamps)

lib.stopAQ(tThr[0])
lib.closeDriver()

