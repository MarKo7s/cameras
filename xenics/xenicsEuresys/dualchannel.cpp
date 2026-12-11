//INCASE YOU WANT TO COMPILE THIS INTO A DLL
//cl.exe /LD testGrab.cpp multicam.lib /I"C:/Program Files (x86)/Euresys/MultiCam/Include" -link -LIBPATH:"C:/Program Files (x86)/Euresys/MultiCam/Lib/"
//cl.exe /LD testGrab.cpp multicam.lib /I"C:/Program Files (x86)/Euresys/MultiCam/Include" -link -LIBPATH:"C:/Program Files (x86)/Euresys/MultiCam/Lib/amd64"
#include <stdio.h>
#include <stdlib.h>

#include "euresysnick.h" 

void GetSurfaceProperties(MCHANDLE hChannel, int *width, int *height, int *pitch, int *size)
{
    McGetParamInt(hChannel, MC_ImageSizeX, width);
    McGetParamInt(hChannel, MC_ImageSizeY, height);
    McGetParamInt(hChannel, MC_BufferPitch, pitch);
    McGetParamInt(hChannel, MC_BufferSize, size);
}

void MakeSurfaces(MCHANDLE hChannel, int m_SurfaceCount, int m_MasterBufferPitch, int m_MasterBufferSize)
{
	MCSTATUS status;
    // Retrieve left image part dimensions
    // GetSurfaceProperties(&m_MasterSizeX, &m_MasterSizeY, &m_MasterBufferPitch, &m_MasterBufferSize);

    // // Retrieve right image part dimensions
    // GetSurfaceProperties(&m_SlaveSizeX, &m_SlaveSizeY, &m_SlaveBufferPitch, &m_SlaveBufferSize);

    //m_MasterSurfaces = new(std::nothrow) MCHANDLE[m_SurfaceCount];
	MCHANDLE* m_MasterSurfaces = (MCHANDLE*) malloc(sizeof(MCHANDLE)*m_SurfaceCount);
	
    //m_SlaveSurfaces = new(std::nothrow) MCHANDLE[m_SurfaceCount];
    
    //m_pMasterImageBuffers = new(std::nothrow) BYTE*[m_SurfaceCount];
	BYTE** m_pMasterImageBuffers = (BYTE**) malloc( sizeof(BYTE*)*m_SurfaceCount);
    
    for (int i = 0; i < m_SurfaceCount; i++) {
        m_MasterSurfaces[i] = 0;
    //    m_SlaveSurfaces[i] = 0;
        m_pMasterImageBuffers[i] = NULL;
    //    m_pSlaveImageBuffers[i] = NULL;
    }

    for (int i = 0; i < m_SurfaceCount; i++) {
        //m_pMasterImageBuffers[i] = new(std::nothrow) BYTE[m_MasterBufferSize];
		m_pMasterImageBuffers[i] = (BYTE*) malloc(sizeof(BYTE)*m_MasterBufferSize);


        // Each buffer is divided in 2 surfaces, one for each channel
        // Create surfaces
        McCreate(MC_DEFAULT_SURFACE_HANDLE, &m_MasterSurfaces[i]);
        // McCreate(MC_DEFAULT_SURFACE_HANDLE, &m_SlaveSurfaces[i]);

        // Associate each surface to the corresponding channel
        // Set surface parameters for channel 0
        McSetParamPtr(m_MasterSurfaces[i], MC_SurfaceAddr, m_pMasterImageBuffers[i]);
        McSetParamInt(m_MasterSurfaces[i], MC_SurfacePitch, m_MasterBufferPitch);
        McSetParamInt(m_MasterSurfaces[i], MC_SurfaceSize, m_MasterBufferSize);

        // // Set surface parameters for channel 1
        // McSetParamPtr(m_SlaveSurfaces[i], MC_SurfaceAddr, m_pSlaveImageBuffers[i]);
        // McSetParamInt(m_SlaveSurfaces[i], MC_SurfacePitch, m_SlaveBufferPitch);
        // McSetParamInt(m_SlaveSurfaces[i], MC_SurfaceSize, m_SlaveBufferSize);

        // Associate surfaces with channels
        // McSetParamInst(m_MasterChannel, MC_Cluster + i, m_MasterSurfaces[i]);
        // McSetParamInst(m_SlaveChannel, MC_Cluster + i, m_SlaveSurfaces[i]);
		status = McSetParamInst(hChannel, MC_Cluster + i, m_MasterSurfaces[i]);
		printf("STATUS %d\n",status);
    }
    // return true;
}

/*
Need to open two channel for the thing to work....
The channels are configured by the cam files.
*/
int OpenDualChannel(MCHANDLE* hC1, MCHANDLE* hC2, int Board1, int Board2, char* camfile1, char* camfile2)
{
	MCSTATUS status = MC_OK;
	MCHANDLE& hChannel1 = *hC1;
	MCHANDLE& hChannel2 = *hC2;
	//  Create a channel.
	status = McCreate(MC_CHANNEL, &hChannel1);
	if (status != MC_OK) goto Finalize;
	
	status = McCreate(MC_CHANNEL, &hChannel2);
	if (status != MC_OK) goto Finalize;

	// Link the channel to a board. Here we take the first board.
	status = McSetParamInt(hChannel1, MC_DriverIndex, Board1);
	if (status != MC_OK) goto Finalize;
    
    status = McSetParamInt(hChannel2, MC_DriverIndex, Board2);
	if (status != MC_OK) goto Finalize;
    
	status = McSetParamStr(hChannel1, MC_Connector, "M");
	status = McSetParamStr(hChannel2, MC_Connector, "M");

	if (camfile1[0] != 0)
	{
		printf("opening Channel 1");
		printf("%s\n",camfile1);
		status = McSetParamStr(hChannel1, MC_CamFile, camfile1);
		if (status != MC_OK) goto Finalize;
	}

	if (camfile2[0] != 0)
	{
		printf("opening Channel 2");
		printf("%s\n",camfile2);
		status = McSetParamStr(hChannel2, MC_CamFile, camfile2);
		if (status != MC_OK) goto Finalize;
	}

	return status;

	Finalize:
	if (status != MC_OK)
	{
		printf("InitChannel Error %d\n",status);
	}

	if (hChannel1)
	{
		McDelete(hChannel1);
	}
	
	if (hChannel2)
	{
		McDelete(hChannel2);
	}

	return status;

}



int setupAQ(MCHANDLE hChannel,ui32 framesPerAquisition)
{
    MCSTATUS status = MC_OK;
	// Set the acquisition mode
	
	if (framesPerAquisition>1)
	{
		status = McSetParamInt(hChannel, MC_AcquisitionMode, MC_AcquisitionMode_HFR); //MC_AcquisitionMode_HFR
		status = McSetParamInt(hChannel, MC_PhaseLength_Fr, framesPerAquisition);
		printf("HIGH FRAME RATE STATUS %d\n",status);
		
	}
	else
	{
		McSetParamInt(hChannel, MC_AcquisitionMode, MC_AcquisitionMode_SNAPSHOT); //MC_AcquisitionMode_HFR
	}
	if (status != MC_OK) goto Finalize;

	// Choose the number of lines per page
	McSetParamInt(hChannel, MC_SeqLength_Fr, MC_INDETERMINATE);
	if (status != MC_OK) goto Finalize;

	// Choose the way the first acquisition is triggered
	McSetParamInt(hChannel, MC_TrigMode, MC_TrigMode_SOFT);
	if (status != MC_OK) goto Finalize;

	// Choose the triggering mode for subsequent acquisitions
	McSetParamInt(hChannel, MC_NextTrigMode, MC_NextTrigMode_REPEAT);
	if (status != MC_OK) goto Finalize;

	McSetParamInt(hChannel,MC_ExposeOverlap,MC_ExposeOverlap_ALLOW);

	status = McSetParamInt(hChannel,MC_AcqTimeout_ms,-1);


    status = McSetParamInt(hChannel, MC_SignalEnable + MC_SIG_SURFACE_PROCESSING, MC_SignalEnable_ON);
	if (status != MC_OK) goto Finalize;

	// status = McSetParamInt(hChannel, MC_SignalEnable + MC_SIG_SURFACE_FILLED, MC_SignalEnable_ON);
	// if (status != MC_OK) goto Finalize;

	status = McSetParamInt(hChannel, MC_SignalEnable + MC_SIG_ACQUISITION_FAILURE, MC_SignalEnable_ON);
	if (status != MC_OK) goto Finalize;

	status = McSetParamInt(hChannel, MC_SignalEnable + MC_SIG_CLUSTER_UNAVAILABLE, MC_SignalEnable_ON);
	if (status != MC_OK) goto Finalize;

    return 0;
    Finalize:
    return 1;


    
}

int initChannelSurface(MCHANDLE hChannel,tSurfaceInfo* ptThr)
{
    MCSTATUS status = MC_OK;
	// Retrieve channel size information.
	status = McGetParamInt(hChannel, MC_ImageSizeX, &ptThr->width);
	if (status != MC_OK) goto Finalize;
	status= McGetParamInt(hChannel, MC_ImageSizeY, &ptThr->height);
	if (status != MC_OK) goto Finalize;  
	status= McGetParamInt(hChannel, MC_BufferPitch, &ptThr->pitch);
	if (status != MC_OK) goto Finalize;  
	status  = McGetParamInt(hChannel, MC_BufferSize, &ptThr->size);
    
	
	
	McSetParamInt(hChannel, MC_SurfaceCount, 256);
	//McSetParamInt(hChannel,MC_ImagePlaneCount,4);
	McSetParamInt(hChannel,MC_MaxFillingSurfaces,MC_MaxFillingSurfaces_MAXIMUM);

	// void MakeSurfaces(MCHANDLE hChannel, int m_SurfaceCount, int m_MasterBufferPitch, int m_MasterBufferSize)
	//MakeSurfaces(hChannel,128, ptThr->pitch, ptThr->size);

	int fillingSurfaces;
	McGetParamInt(hChannel, MC_MaxFillingSurfaces, &fillingSurfaces);
    printf("%d, %d, %d, %d filling surfaces %d\n",ptThr->width,ptThr->height,ptThr->pitch,ptThr->size,fillingSurfaces);

    return 0;
    Finalize:
        return 1;
	
}

//  Create a channel and set its parameters
int PrepareDualChannel(MCHANDLE hChannel1,MCHANDLE hChannel2, tThrDual** ppsPhxSnap, ui32 framesPerAquisition)
{
	MCSTATUS status = MC_OK;
    tPhxSnap* psPhxSnap;
    tThrDual* ptThr;
   
    psPhxSnap = (tPhxSnap *) calloc(1,sizeof(tPhxSnap)    );
    ptThr     = (tThrDual *) calloc(1, sizeof(tThrDual)    );

    setupAQ(hChannel1,framesPerAquisition);
    setupAQ(hChannel2,framesPerAquisition);
	//McSetParamInt(hChannel2, MC_TrigMode, MC_TrigMode_SOFT);



    initChannelSurface(hChannel1, &ptThr->surface1);
    initChannelSurface(hChannel2, &ptThr->surface2);

	psPhxSnap->running = FALSE;
    ptThr->psPhxSnap   = psPhxSnap;
    ptThr->hChannel1     = hChannel1;
    ptThr->hChannel2     = hChannel2;
    ptThr->dwGrabbed    = 0;
    ptThr->dwAcquired   = 0;
    ptThr->fLastGrabbed  = 0;
	ptThr->framesPerAquistion = framesPerAquisition;

	*ppsPhxSnap  = ptThr; ///Set the pointer handle
    

	return 0;

}

void swapBuffer(tThrDual *psPhxSnap,ui32 numBuffers, ui8* buffers, long long* timestamps, int* ipFrameCounters, int inject, int circular)
{
	tBuffer* buffer = (tBuffer *) calloc(1, sizeof(tBuffer)    );

	buffer->timestamps      = timestamps;
	buffer->ipFrameCounters = ipFrameCounters;
	buffer->buffers  =  buffers;
	buffer->numBuffers = numBuffers;

	if (circular ==0) buffer->fillOnce=true;

	if (inject>0)
	{
		//issue command to the loop

		psPhxSnap->psPhxSnap->commandData = (void*) buffer;
		psPhxSnap->psPhxSnap->command = 1;
	}
	else
	{
		//brave swap!!! 
		//psPhxSnap->buffer = buffer;
	}

}

void swapBuffer2(tThrDual *psPhxSnap, tBuffer *buffer, int inject, int circular)
{

	if (circular ==0) 
	{

		printf("ISSUEING COMMAND TO LOAD NON CIRCULAR BUFFER\n");
		buffer->fillOnce=true;
		
		psPhxSnap->psPhxSnap->commandData = (void*) buffer;
		psPhxSnap->psPhxSnap->command = 1;



	}
	{
		psPhxSnap->circular = buffer; //We will always have a backup circular buffer to fill 
	}


}


// Start the image acquisition, images are processed in the callback
int startAQDual(tThrDual *psPhxSnap) 
{
	MCHANDLE hChannel1 = psPhxSnap->hChannel1;
    MCHANDLE hChannel2 = psPhxSnap->hChannel2;
	MCSTATUS status = 0;

	tPhxSnap* pCont = psPhxSnap->psPhxSnap;

   printf("STARTING THREAD\n");

   DWORD ThreadID;
   psPhxSnap->pThread = (void *)CreateThread( 
            NULL,                   // default security attributes
            0,                      // use default stack size  
            GrabDualThreadProc,       // thread function name
            psPhxSnap,          // argument to thread function 
            0,                      // use default creation flags 
            &ThreadID);   // returns the thread identifier

	SetThreadPriority(psPhxSnap->pThread , THREAD_PRIORITY_TIME_CRITICAL);
	printf("STARTED THREAD with ID %d\n",ThreadID);
	return 0;

	

Finalize:
	if (status!=MC_OK)
	{
		pCont->running = FALSE;
		printf("Acquire Error %d\n",status);
	}

	if (hChannel1)
	{
		McDelete(hChannel1);
	}

    if (hChannel2)
	{
		McDelete(hChannel2);
	}
}

int stopAQDual(tThrDual *psPhxSnap)
{
	MCHANDLE hChannel1 = psPhxSnap->hChannel1;
    MCHANDLE hChannel2 = psPhxSnap->hChannel2;
	MCSTATUS status = 0;

	psPhxSnap->psPhxSnap->running = false;
	status= McSetParamInt(hChannel1, MC_ChannelState, MC_ChannelState_IDLE);
    status= McSetParamInt(hChannel2, MC_ChannelState, MC_ChannelState_IDLE);

	printf("Waiting for Thread to die\n");
	jointhread(psPhxSnap->pThread);
	printf("Thread Dead\n");
	//FREEEDOM!!!
//    free(psPhxSnap->buffers);
//    free(psPhxSnap->timestamps);
//    free(psPhxSnap->ipFrameCounters);
   return 0;

}

int  WaitForSignal(MCSIGNAL signal, MCHANDLE hChannel, UINT32 timeout,
                                             PMCSIGNALINFO cSignalInfo)
{

	MCSTATUS status = 0;
    memset(cSignalInfo, 0, sizeof(cSignalInfo));
    // CALLBACK REASONS
// #define MC_MAX_EVENTS                       12
// #define MC_SIG_ANY                          0
// #define MC_SIG_SURFACE_PROCESSING           1
// #define MC_SIG_SURFACE_FILLED               2
// #define MC_SIG_UNRECOVERABLE_OVERRUN        3
// #define MC_SIG_FRAMETRIGGER_VIOLATION       4
// #define MC_SIG_START_EXPOSURE               5
// #define MC_SIG_END_EXPOSURE                 6
// #define MC_SIG_ACQUISITION_FAILURE          7
// #define MC_SIG_CLUSTER_UNAVAILABLE          8
// #define MC_SIG_RELEASE                      9
// #define MC_SIG_END_ACQUISITION_SEQUENCE     10
// #define MC_SIG_START_ACQUISITION_SEQUENCE   11
// #define MC_SIG_END_CHANNEL_ACTIVITY         12
    status = McWaitSignal(hChannel, signal, timeout, cSignalInfo);

	if (status == 0)
	{
		return cSignalInfo->Signal;
	}
    return -1000;
}




DWORD WINAPI GrabDualThreadProc(LPVOID Param)
{
    MCSTATUS status = 0;
	int status2 = 0 ;
	long long timestamp1;
	long long timestamp2;
	long long *timestamp;

	long long lastfpstime;

	int c1frame = 0;
	int c2frame = 0;

	int nextValidFrame = 0 ; // This will always be the max of the two frames....

	int *cframe;
	int lastframe;

	int c1ActCount = 0;
	int c2ActCount = 0;

	int fillCirc = 0;

	//Counters to keep track of filled surfaces...
	int c1Filled = 0;
	int c2Filled = 0;
	int *cFilled;

	int *cActCount;

	tBuffer* currentBuffer;
	
	tBuffer* tempBuffer;
	tBuffer* circularBuffer; //## should we always have this one just incase?

    tThrDual *psPhxSnap = (tThrDual *) Param;
    tPhxSnap* pCont = psPhxSnap->psPhxSnap;

	MCHANDLE hSurface;
	BYTE *pImage;
    
    MCHANDLE hChannel1 = psPhxSnap->hChannel1;
    MCHANDLE hChannel2 = psPhxSnap->hChannel2;

	MCHANDLE hChannel ; // Use this for simplified loop

	MCSIGNALINFO cSignalInfo;

    
	status = McSetParamInt(psPhxSnap->hChannel1, MC_ChannelState, MC_ChannelState_ACTIVE);
	if (status != MC_OK) stopAQDual(psPhxSnap);
	status = McSetParamInt(psPhxSnap->hChannel2, MC_ChannelState, MC_ChannelState_ACTIVE);
	if (status != MC_OK) stopAQDual(psPhxSnap);

	//Assuming these take some time to start...

	status = McSetParamInt(psPhxSnap->hChannel1, MC_ForceTrig, MC_ForceTrig_TRIG);
	if (status != MC_OK) stopAQDual(psPhxSnap);
	status = McSetParamInt(psPhxSnap->hChannel2, MC_ForceTrig, MC_ForceTrig_TRIG);
	if (status != MC_OK) stopAQDual(psPhxSnap);

	// Start Acquisitions for this channel.
	pCont->running = TRUE; 


	ui32 dwPayloadSize = psPhxSnap->surface1.pitch*psPhxSnap->surface1.height;//*psPhxSnap->framesPerAquistion;
	printf("PAYLOAD SIZE %d\n",dwPayloadSize);
	cframe = &c1frame;
	int loopidx = 0;

	currentBuffer = NULL; // Should be loaded up before hand!
	circularBuffer = psPhxSnap->circular; // Should be loaded up before hand!
	
	lastfpstime = 0;
	while (pCont->running) { // <--- should really make this a list too....
	   loopidx++;
	   //Could do it this way... ALWAYS KEEP gRABBER MESSAGES SYNCHRONIZED
	   if (loopidx&1)
	   {
		   hChannel = hChannel1;
		   cframe   = &c1frame;
		   cActCount = &c1ActCount;
		   timestamp = &timestamp1;
		   cFilled  = &c1Filled;
	   }
	   else
	   {
		   hChannel = hChannel2;
		   cframe = &c2frame;   
		   cActCount = &c2ActCount;
		   timestamp = &timestamp2;
		   cFilled  = &c2Filled;
	   }

		// Get Signal Information
	    status2 = WaitForSignal(MC_SIG_ANY, hChannel, 0, &cSignalInfo);

		//CHECK FOR MODE FLAGS.....
		//????  Idea would be to change a flag somewhere, then the system knows it is time to do something else.....
		switch( pCont->command)
		{
			case 1:
				printf("GOT A COMMAND\n");
				nextValidFrame = max(c2frame+getFilledSurfaces(hChannel1), c1frame+getFilledSurfaces(hChannel1));  //We are currenty awaiting or filling this frame...  
				printf("c1frame %d,c2frame %d,nextvalid %d\n",c1frame,c2frame,nextValidFrame);
				
				if (currentBuffer)
				{
					currentBuffer->nextbuffer	= (tBuffer*) pCont->commandData;
					currentBuffer->nextbuffer->startedFilling = true;
					currentBuffer->nextbuffer->firstBuffer = currentBuffer->firstBuffer  + currentBuffer->numBuffers;  //Don't fill this guy until 

				}
				else
				{
					//This means that current buffer does not exist!!!! So, set it
					//printf("GOING TO FILL BUFFER at frame %d")
					currentBuffer	= (tBuffer*) pCont->commandData;
					currentBuffer->startedFilling = true;
					currentBuffer->firstBuffer = nextValidFrame;  //Don't fill this guy until 
				}

				//Set it to zero
				pCont->command = 0; 
				break;
			case 2:
				//quit???
				break;
		}

		
       
		if (status2 == MC_SIG_SURFACE_PROCESSING)
		{

			hSurface = cSignalInfo.SignalInfo;
			//Grab when grabber thinks we got the timestamp			
			McGetParamInt64(hSurface, MC_TimeStamp_us, timestamp);

			//What we thought our last frame was....
			lastframe = *cframe;
			McGetParamInt(hSurface, MC_TimeCode, cframe);
			const int offset = (hChannel == hChannel2);

			//Just check for dropped frame on a channel....
			if ((*cframe-lastframe)>1)
			{
				//indicates the lastframe was dropped!!! 
				printf("DROPPED %d FRAMES ON CHANNEL %d, bufers on 0,1 %d,%d\n", *cframe-lastframe-1,offset,c1Filled,c2Filled);
			}

			McGetParamPtr(hSurface,MC_SurfaceAddr,(PVOID*)&pImage);

			//Choose which buffer to dump the data....
			fillCirc =0; 
			if (  currentBuffer )
			{

				status = fillBufferDual(currentBuffer, pImage, *cframe, timestamp, dwPayloadSize, offset, psPhxSnap->framesPerAquistion);
				
				if ( status!=0)
				{					
					currentBuffer->droppedFrames++;
					//Means buffer was fill..
					if (currentBuffer->nextbuffer)
					{
						status = fillBufferDual(currentBuffer->nextbuffer, pImage, *cframe, timestamp, dwPayloadSize, offset, psPhxSnap->framesPerAquistion);
						//NO Worries.. put the frames in our backup circular buffer...
						if (status!=0)
						{
							fillCirc = 1;
							
						}
						else
						{
							currentBuffer->nextbuffer->fLastGrabbed = min(c2frame,c1frame);
						}
						
					}
					else
					{
						fillCirc=1;
					}


				}
				else
				{
					currentBuffer->fLastGrabbed = min(c2frame,c1frame);
				}
				

				if (   (min(c2frame,c1frame) - currentBuffer->firstBuffer) >= currentBuffer->numBuffers )
				{
					//VERY SMALL CHANCE SOME WIERD THREAD THINGS HAPPENS and current buffer goes to null.....
					tempBuffer = currentBuffer;
					currentBuffer = currentBuffer->nextbuffer;
					tempBuffer->filled=true;
					
					printf("SWAPPED BUFFER OUT %d\n",currentBuffer);
				}
			}
			else if(circularBuffer || fillCirc)
			{
				//Fill the circular buffer...  
				status = fillBufferDual(circularBuffer, pImage, *cframe, timestamp, dwPayloadSize, offset, psPhxSnap->framesPerAquistion);
				circularBuffer->fLastGrabbed = min(c2frame,c1frame);
			}
			

			//FREE THE SURFACE
			McSetParamInt(hSurface, MC_SurfaceState, MC_SurfaceState_FREE);
			(*cFilled)--;
			psPhxSnap->psPhxSnap->fBufferGrabbed = min(c2frame,c1frame); // Current Buffer # is the minimum of the grabbed buffer


		}

		else if (status2 == MC_SIG_CLUSTER_UNAVAILABLE)
		{
			//(*cActCount)++;
			//indicates a frame is grabbed...
		}

	}
    return 0; 
}


int fillBufferDual(tBuffer *toFill, BYTE *buffer, int bufferidx, long long *timestamp, ui32 dwPayloadSize, int right, int phases)
{	
	long long localIndex = bufferidx - toFill->firstBuffer;


	// figure out which buffer is open, fill it up
	if (localIndex>=0 )
	{
		//OK, the bufferidx is larger than our first designated buffer.
		if (toFill->fillOnce)
		{
			if (localIndex >= toFill->numBuffers) // if local index == numBuffers we are overrun!!! 
			{
				return 1; // Buffer cannot accept anymore!!
			}
		}
		else
		{
			//CIRCULAR!!! 
			localIndex = localIndex % toFill->numBuffers; 
		}

		//Good to go to fill!!! 
		ui8* buffertofill= (toFill->buffers + localIndex*dwPayloadSize*2 + right*8);
		int i=0;

		for(; i<dwPayloadSize; i+=8, buffertofill+=16, buffer+=8)
		{
			buffertofill[0] = buffer[0];
			buffertofill[1] = buffer[1];
			buffertofill[2] = buffer[2];
			buffertofill[3] = buffer[3];
			buffertofill[4] = buffer[4];
			buffertofill[5] = buffer[5];
			buffertofill[6] = buffer[6];
			buffertofill[7] = buffer[7];
		}

		for(int j=0;j<phases;j++)
		{
			toFill->ipFrameCounters[localIndex*2*phases + 2*j + right] = bufferidx*phases+j; 
			toFill->timestamps[localIndex*2*phases + 2*j     +  right] = *timestamp; 
		}
		//printf("FILLED\n");
		return 0;
	}
	else
	{
		return -1; //TOO EARLY
	}
	
}



int framesReadyDual(tThrDual *psPhxSnap, int lastframe)
{
   ui32 framesReady = (psPhxSnap->circular->fLastGrabbed - lastframe)*psPhxSnap->framesPerAquistion;
   return framesReady;

}

int getFilledSurfaces(MCHANDLE hChannel)
{
		//Check the Cluster stats
	int numSurfaces;
	int surfState;
	int filled=0;
	int processing=0;
	MCHANDLE m_Surface;
	McGetParamInt(hChannel,MC_SurfaceCount,&numSurfaces);
	for (int i =0; i<numSurfaces;i++)
	{
		McGetParamInst(hChannel,MC_Cluster+i,&m_Surface);
		McGetParamInt(m_Surface,MC_SurfaceState,&surfState);
		filled += surfState==MC_SurfaceState_FILLED;
		processing += surfState==MC_SurfaceState_PROCESSING;
		// printf("SURFC %d, State %d\n",i,surfState==MC_SurfaceState_FILLED);
	}
	return filled;

}

void printstats(tThrDual *psPhxSnap)
{
	printf("Buffers grabbed %d\n", psPhxSnap->psPhxSnap->fBufferGrabbed);
	printf("Buffer info:\n sstarted filling %d\n grabbed %d\n",
			 psPhxSnap->circular->startedFilling,
			 psPhxSnap->circular->fLastGrabbed);

	int filled1 = getFilledSurfaces(psPhxSnap->hChannel1);
	int filled2 = getFilledSurfaces(psPhxSnap->hChannel2);
	

	printf("SURFACES Filled %d, %d\n",filled1,filled2);

}


void getstatsdual(tThrDual *psPhxSnap, double* fps, ui32* lastgrabbed )
{
   //return psPhxSnap->fps;
   McGetParamFloat(psPhxSnap->hChannel1, MC_PerSecond_Fr, fps);

   //*fps = psPhxSnap->fps;
   *lastgrabbed = psPhxSnap->psPhxSnap->fBufferGrabbed;
}