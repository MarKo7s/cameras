from __future__ import annotations

import numpy as np

try:
    from ._euresys import ffi, lib
except ImportError as exc:  # pragma: no cover - host build required
    raise ImportError(
        "cameras.xenics.xenicsEuresys requires the built _euresys extension. "
        "On a machine with Euresys MultiCam SDK, run: "
        "python xenics/xenicsEuresys/buildEuresys.py"
    ) from exc

lib.initDriver()  # INIT THE DRIVER


class EuresysCamera:
    def __init__(self, board=0, camfile=b"", buffer_size: int = 12000):
        chan = ffi.new("MCHANDLE*")
        lib.OpenChannelSingle(chan, board, camfile + b"\x00")
        self.streaming = False
        self.chan = chan[0]
        self.tThr = None
        self.board = board
        self.buffer_size = int(buffer_size)
        self.dtype = np.uint16

    
    def setGrabberFrame(self):
        #This one queries the camera for the ROI size, possible bit depth and other things, then sets up the camera..
        ## THIS BETTER BE IMPLEMENTED by the ACTUAL CAMERA DRIVER    
        im = self.grabIM()
        
        print('setting framegrabber params',im)
        lib.setupROI(self.chan, im['width'], im['height'])
        self.im = im

    def startAQ(self, asynch=0):
        tThr = ffi.new("tThr**")
        lib.PrepareSingleChannel(self.chan, tThr)
        lib.startAQ(tThr[0], self.buffer_size)
        self.tThr = tThr[0]
        self.streaming = True 

    def stopAQ(self):
        if self.tThr is not None:
            lib.stopAQ( self.tThr )
            self.streaming = False

    def startStream(self,buffers):
        if not self.streaming:
            try:
                self.setGrabberFrame()
            except Exception as E:
                print('COULD NOT setup frames')
                print(E)
                return
            self.startAQ(asynch=1)

    def flushBuffers(self):
        pass ## don't think this does anything now...
            # phxc.flushBuffer(self.mem)
        #int flushBuffer(tThr *psPhxSnap)

    def stopStream(self):
        self.stopAQ()

    def swTrigger(self):
        res = lib.softTriggerCC1(self.chan)
        print(res)
        #pass

        #phxc.triggerCCOUT(self.mem)
        ##Restore the external trigger source....
        #phxc.extTriggerCCOUTCHX(self.mem)

        #print('triggered')

    def stats(self):
        fps = ffi.new("double *")
        lastgrabbed = ffi.new("unsigned int*")
        lib.getstats(self.tThr, fps, lastgrabbed )
        
        return dict(fps=fps[0],lastframe=lastgrabbed[0])
    
    def setBuffers(self,buffers):
        pass

    def grabAsync(self,frames=1,buffer=None,tail=0):

        frames_ready = lib.framesReady(self.tThr)
        
        if frames_ready>=frames:

            if buffer is None:
                buffer = np.empty( (frames, self.im['height'],self.im['width']),dtype=self.dtype) 
                timestamps = np.empty( (frames),dtype=np.int64)            
                framecounters = np.empty( (frames),dtype=np.int32)  
            
            res = lib.grabFromBufferAsync(self.tThr, ffi.from_buffer(buffer), ffi.from_buffer(timestamps), ffi.from_buffer(framecounters), frames,  1)
            if res>0:

                return buffer,timestamps,framecounters

        return None

    def grabTail(self,frames=1,buffer=None):
        if buffer is None:
            buffer = np.empty( (frames, self.im['height'],self.im['width']),dtype=self.dtype)
            timestamps = np.empty( (frames),dtype=np.int64)    
            framecounters = np.empty( (frames),dtype=np.int32)            

            res = lib.grabFromBufferAsync(self.tThr, ffi.from_buffer(buffer), ffi.from_buffer(timestamps), ffi.from_buffer(framecounters), frames,  1)
            
            if res>0:
                return buffer,timestamps,framecounters
        return None

    def grab3(self,frames,tail=0):
        res = self.grabAsync(frames=frames,tail=tail)
        if res is not None:
            
            return res
        return None

    def grab(self,N=1000,reque=False):

        
        while True:
            res = self.grabAsync(frames=N)
            if res is not None:
                #blocks = np.arange(res.shape[0])
                return res#,blocks



    def grabFrame(self):
        pass



class EuresysCameraDual:
    def __init__(
        self,
        board1=0,
        board2=1,
        camfile1=b"",
        camfile2=b"",
        buffer_size: int = 10000,
    ):
        chan1 = ffi.new("MCHANDLE*")
        chan2 = ffi.new("MCHANDLE*")
        lib.OpenDualChannel(
            chan1, chan2, board1, board2, camfile1 + b"\x00", camfile2 + b"\x00"
        )
        self.streaming = False
        self.chan1 = chan1[0]
        self.chan2 = chan2[0]
        self.tThr = None
        self.board1 = board1
        self.board2 = board2
        self.dtype = np.uint16
        self.circularBuffer = None
        self.lib = lib
        self.framesPerAquistion = 1
        self.buffer_size = int(buffer_size)
        self.bufferdict = {}

    
    def setGrabberFrame(self):
        #This one queries the camera for the ROI size, possible bit depth and other things, then sets up the camera..
        ## THIS BETTER BE IMPLEMENTED by the ACTUAL CAMERA DRIVER    
        im = self.grabIM()
        
        #print('setting framegrabber params')

        #HALF THE FRAME IS USED HERE!!!
        lib.setupROI(self.chan1, im['width']//2, im['height'])#*self.framesPerAquistion)
        lib.setupROI(self.chan2, im['width']//2, im['height'])#*self.framesPerAquistion)
        self.im = im
        #print('DONE SETTING UP THE CHANNELS')

    def createBuffer(self,frames):

        buffer = np.empty( (frames, self.im['height'],self.im['width']),dtype=self.dtype) 
        timestamps = np.zeros( (frames,2),dtype=np.int64)            
        framecounters = np.zeros( (frames,2),dtype=np.int32)  
        
        return buffer,timestamps,framecounters

    def createBuffer2(self,frames):
        """Frames will always be the number of camera frames
        CAMERA BUFFERS will be frames/framesperaquisition
        framecounters will be in cameraframes"""
        
        cbuffer = ffi.new("tBuffer*") ## initialize and fill with zeros... Easier than doing it in C

        ### NUMPY OWNS THE DATA... DON't need to worry about C trying to MALLOC it...
        buffer = np.empty( (frames, self.im['height'],self.im['width']),dtype=self.dtype) 
        timestamps = np.zeros( (frames,2),dtype=np.int64)            
        framecounters = np.zeros( (frames,2),dtype=np.int32)  

        #casting added to avoid warnings
        cbuffer.timestamps      = ffi.cast("long long*",ffi.from_buffer(timestamps))
        cbuffer.ipFrameCounters = ffi.cast("int*",ffi.from_buffer(framecounters))
        cbuffer.buffers  =  ffi.from_buffer(buffer)
        cbuffer.numBuffers = frames//self.framesPerAquistion
        
        self.bufferdict[cbuffer] = [cbuffer,buffer,timestamps,framecounters] #don't loose these guys!!
        return cbuffer

    def injectBuffer(self,frames):
        injectbuffer = self.createBuffer2(frames)
        lib.swapBuffer2(self.tThr, injectbuffer, 1, 0) #DON't inject cirulacr
        return injectbuffer
        

    def startAQ(self,asynch=0):
        tThr = ffi.new("tThrDual**") #MAKE A POINTER to stuff <--- we could actually do all this internally...
        lib.PrepareDualChannel(self.chan1,self.chan2, tThr, self.framesPerAquistion)
        #lib.ExternalTrigger(self.chan1)
        self.FrameGrabberTriggerSet() #Routes CC1 camera link port though the backinput of euresys
        
        self.circularBuffer = self.createBuffer2(
            self.buffer_size * self.framesPerAquistion
        )

        lib.swapBuffer2( tThr[0], self.circularBuffer,  0, 1) #INJECT A CIRCULAR BUFFER

        lib.startAQDual(tThr[0]) 
        self.lastGrabbed = 0 ### convinience
        self.tThr = tThr[0]
        self.streaming = True 

    def stopAQ(self):
        if self.streaming:
            lib.stopAQDual(self.tThr)
            self.streaming = False

    def startStream(self):  #<--- need to implement programable buffers.. its all hard coded in the c-file now...
        if not self.streaming:
            try:
                self.setGrabberFrame()
                print('FRAME GRABBER ACQUISITION: SUCCESS')
            except Exception as E:
                print('ERROR SETTTING UP FRAME GRABBER', E)
                return
            self.startAQ(asynch=1)
            

    def flushBuffers(self):
        pass ## don't think this does anything now...
            # phxc.flushBuffer(self.mem)
        #int flushBuffer(tThr *psPhxSnap)

    def stopStream(self):
        self.stopAQ()

    #This is the one one it works for software trigger
    def swTrigger(self,brd):
        res = lib.softTriggerCC1(brd)        
        #print(res,res1,res2)
        return(res)
    
    #This will bypass back input of the grabber to the cameralink cc1 port
    def FrameGrabberTriggerSet(self):
         res = lib.ExternalTrigger(self.chan1)
         if res == 0:
            print('CC1 camera link routed through euresys for external triggering') 

    #This does not work
    def ManualTrigger(self):
        res = lib.ManualExternalTrigger(self.chan1)
        print(res)
 
    def stats(self):
        fps = ffi.new("double *")
        lastgrabbed = ffi.new("unsigned int*")
        lib.getstatsdual(self.tThr, fps, lastgrabbed )
        
        return dict(fps=fps[0],lastframe=lastgrabbed[0])
    
    def setBuffers(self,buffers):
        pass

    def popBuffer(self,buffer):
        if buffer.filled:
            
            return self.bufferdict.pop(buffer)
        
        return None,None,None,None
            


    def grabAsync(self,frames=1,buffer=None,tail=0):
        """pulls from the circular buffer"""
        cffiBuffer = self.circularBuffer

        ### last grabbed will be in the framesper acqusiont
        frames_ready = cffiBuffer.fLastGrabbed*self.framesPerAquistion - self.lastGrabbed

        frames_ready = min(frames_ready,  cffiBuffer.numBuffers*self.framesPerAquistion)
        #print("LaST GRABBED",self.lastGrabbed)
        #print("fLastGrabbed",cffiBuffer.fLastGrabbed)
        if frames_ready>=frames:
            #print('GRABBING FRAMES',frames)

            buffer,timestamps,framecounters = self._copyBuffer(cffiBuffer,frames)
        
            framecounterfault = framecounters[:,0] != framecounters[:,1]
            
            if (np.sum(framecounterfault)>0):
                print('DROPPED FRAMES IN DATA')
                print(np.where(framecounterfault==1))

            self.lastGrabbed = np.max(framecounters)#//self.framesPerAquistion #<----

            return buffer,timestamps,framecounters

        return None

    def _copyBuffer(self, cffiBuffer, frames):
        ## intended to copy out of a buffer on the c thread into the python
        buffer,timestamps,framecounters = self.createBuffer(frames)

        #print('BUFFER INFO',cffiBuffer.firstBuffer)
        localIndex = cffiBuffer.fLastGrabbed - cffiBuffer.firstBuffer
        localIndex = localIndex % cffiBuffer.numBuffers
        localIndex*=self.framesPerAquistion

#        print(localIndex, cffiBuffer.numBuffers)

        junk,bufferO,timestampsO,framecountersO = self.bufferdict[cffiBuffer]

 #       print(buffer.shape,bufferO.shape)
        
        if frames<= localIndex+1:
            buffer[:] = bufferO[localIndex+1-frames:localIndex+1]
            timestamps[:] = timestampsO[localIndex+1-frames:localIndex+1]
            framecounters[:] = framecountersO[localIndex+1-frames:localIndex+1]
        else:
            
            tail = (frames-localIndex-1)  #number of frames from end to grab
            #print(tail)
            buffer[ :tail ]      =  bufferO[-tail:]           # 
            timestamps[:tail]    = timestampsO[-tail:]
            framecounters[:tail] = framecountersO[-tail:]

            buffer[ tail: ]      =  bufferO[:frames-tail]           # 
            timestamps[tail:]    = timestampsO[:frames-tail]           # 
            framecounters[tail:] = framecountersO[:frames-tail]           # 


        return buffer,timestamps,framecounters 

    def grabTail(self,frames=1,buffer=None):
        ## this version of grab tail just returns the last set of frames regardless.....
        return self._copyBuffer(self.circularBuffer,frames)
            

    def grab3(self,frames,tail=0):
        res = self.grabAsync(frames=frames,tail=tail)
        if res is not None:
            
            return res
        return None

    def grab(self,N=1000,reque=False):

        
        while True:
            res = self.grabAsync(frames=N)
            if res is not None:
                #blocks = np.arange(res.shape[0])
                return res#,blocks



    def grabFrame(self):
        pass

    def close(self):
        self.stopStream()
