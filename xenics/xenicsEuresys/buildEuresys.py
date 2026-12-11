from cffi import FFI
ffibuilder = FFI()


#windows comand ifyou want to build the dll...
#//cl.exe /LD testGrab.cpp multicam.lib /I"C:/Program Files (x86)/Euresys/MultiCam/Include" -link -LIBPATH:"C:/Program Files (x86)/Euresys/MultiCam/Lib/amd64"

#put all the functions you want to be able to grab in this file!!! 
# These are just a selection of the c header file that we need to expose to python.
ffibuilder.cdef("""
typedef unsigned int MCHANDLE;

typedef unsigned char ui8;
typedef unsigned int ui32;
typedef int BOOL;

typedef struct
{
   /* Control Flags */
    BOOL fBufferReady;
    int fBufferCount;
    int fFrameCount;
    int fBufferGrabbed;
    long long lBufferTime;
    BOOL running;

      int    command; // Pretend we got a command to do something... will enumerate later...
    void*  commandData; //
    
    int    mode; 
    void  *modeData; // userdata....

} tPhxSnap;


typedef struct
{
   /* data */
   
   ui8* buffers;
   long long* timestamps; //Timestamps
   int* ipFrameCounters; //Timestamps

   double fps; // keeptrack if we want...
   
   ui32 numBuffers; /*Set once*/
   ui32 bufferidx;
   ui32 dwAcquired;
   ui32 dwGrabbed;

   ui32 fLastGrabbed;

   /*Keep the context*/
   tPhxSnap* psPhxSnap; /* does not change*/

   int width;
   int height;
   int pitch;


   MCHANDLE hCamera;  /*does not change*/
} tThr;



typedef struct
{
   int width;
   int height;
   int pitch;
   int frames;
   int size;
} tSurfaceInfo;

typedef struct tBuffer tBuffer;
struct tBuffer
{
   ui8* buffers;
   long long* timestamps; //Timestamps
   int* ipFrameCounters; //FrameCounters  MAKE IT's SIZE +1
   int* lastFilled;

   int numBuffers; /*Set once*/
   
   int bufferidx;
   int dwAcquired;
   int dwGrabbed;

   int fLastGrabbed;

   int width;
   int height;
   int pitch;
   int frames;

   int firstBuffer; // indicates which buffer we start filling from....
   

   BOOL startedFilling; // indicates if we have started filling it or not! 
   BOOL filled;   // if it is filled or not...
   BOOL fillOnce; // if we fill it once, then do nothing
   int droppedFrames;

   tBuffer* nextbuffer; //for pingpong magic...
   tBuffer* prevbuffer; //for pingpong magic...


};

typedef struct
{

   double fps; // keeptrack if we want...

   ui32 bufferidx;
   ui32 dwAcquired;
   ui32 dwGrabbed;

   ui32 fLastGrabbed;

   ui32 framesPerAquistion;

   /*Keep the context*/
   tPhxSnap* psPhxSnap; /* does not change*/

   tSurfaceInfo surface1;
   tSurfaceInfo surface2;

   void* pThread;

   MCHANDLE hChannel1;  /*does not change*/
   MCHANDLE hChannel2;  /*does not change*/

   //tBuffer* nextbuffer;  //next buffer for pingpong style filling...  once you fill up buffer, release it, then either fillup the next buffer or the circular buffer...
   tBuffer* circular; //Pointer to our Circular Buffer  <-- Backup Circular Buffer


} tThrDual;


int OpenChannelSingle(MCHANDLE* hC,int Board, char* camfile);
int initDriver();
long long getMicrotime();
int PrepareSingleChannel(MCHANDLE hChannel, tThr** ppsPhxSnap) ;
int stopAQ(tThr *psPhxSnap);
int startAQ(tThr *psPhxSnap, int numBuffers) ;
void closeDriver();
void status(tThr *psPhxSnap);
int grabFromBufferAsync(tThr *psPhxSnap, unsigned char *pBlock, long long* plTimeStamps, int* fFrameCounters, int frames,  int grabtail);
int OpenSerial(int board,char* port);
int setupROI(MCHANDLE hChannel, int width, int height);
void getstats(tThr *psPhxSnap, double* fps, ui32* lastgrabbed );
int framesReady(tThr *psPhxSnap);

//TRIGGERING STUFF
int ExternalTrigger(MCHANDLE hChannel);
int softTriggerCC1(int board);
int ManualExternalTrigger(MCHANDLE hChannel);

//DUAL CHANNEL STUFF
int stopAQDual(tThrDual *psPhxSnap);
//EXPORT int stopAQDual(tThrDual *psPhxSnap);
int startAQDual(tThrDual *psPhxSnap); 
int PrepareDualChannel(MCHANDLE hChannel1, MCHANDLE hChannel2, tThrDual** ppsPhxSnap,ui32 framesPerAquisition );
int OpenDualChannel(MCHANDLE* hC1, MCHANDLE* hC2, int Board1, int Board2, char* camfile1, char* camfile2);
//int grabFromBufferAsyncDual(tThrDual *psPhxSnap, void *pBlock, long long* plTimeStamps, int* fFrameCounters, int frames,  int grabtail);
int framesReadyDual(tThrDual *psPhxSnap, int lastframe);
void getstatsdual(tThrDual *psPhxSnap, double* fps, ui32* lastgrabbed );
void swapBuffer(tThrDual *psPhxSnap,ui32 numBuffers,ui8* buffers, long long* timestamps, int* ipFrameCounters, int inject, int circular);
void printstats(tThrDual *psPhxSnap);
void swapBuffer2(tThrDual *psPhxSnap, tBuffer *buffer, int inject, int circular);

""")

# with open('euresysnick.h') as f:
#     data = ''.join([line for line in f if not line.startswith('#')])
#     data = data.replace('EXPORT', '')
#     ffibuilder.embedding_api(data)

ffibuilder.set_source("_euresys",  # name of the output C extension
"""
   #include "euresysnick.h"
""",
    sources=['testGrab.cpp', 'dualchannel.cpp', 'threadingstuff.cpp'],   # includes pi.c as additional sources
    include_dirs=["C:/Program Files (x86)/Euresys/MultiCam/Include"],
    library_dirs= ["C:/Program Files (x86)/Euresys/MultiCam/Lib/amd64"],
    #extra_objects = ["C:/Program Files (x86)/Euresys/MultiCam/Lib/amd64/multicam.lib"],
    libraries=['multicam'])    # on Unix, link with the math library

if __name__ == "__main__":
    #ffibuilder.compile(target="nickeuresys.*",verbose=True) #This builds a dll that you can call from c
    ffibuilder.compile(verbose=False,debug=False) # this builds a python extension you can directly call
    #ffibuilder.compile(verbose=False,debug=True)