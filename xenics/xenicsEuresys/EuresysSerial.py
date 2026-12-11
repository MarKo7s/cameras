#Wrapper to Euresys serial clseremc.dll... could not figure out how to get windows to recognize the com port, so I did it this way.... GAH!!! 
from cffi import FFI
ffi = FFI()


#//cl.exe /LD testGrab.cpp multicam.lib /I"C:/Program Files (x86)/Euresys/MultiCam/Include" -link -LIBPATH:"C:/Program Files (x86)/Euresys/MultiCam/Lib/amd64"

#put all the functions you want to be able to grab in this file!!! 
ffi.cdef(""" 
	 int  clSerialInit(unsigned long SerialIndex, void** SerialRefPtr);
	 int  clSerialWrite(void* SerialRef, char* Buffer, unsigned long* BufferSize, unsigned long SerialTimeout);
	 int  clSerialRead(void* SerialRef, char* Buffer, unsigned long* BufferSize, unsigned long SerialTimeout);
	 int  clSerialClose(void* SerialRef);

	 int  clGetManufacturerInfo(char* ManufacturerName, unsigned int* BufferSize, unsigned int *Version);
	 int  clGetNumSerialPorts(unsigned int* NumSerialPorts);
	 int  clGetSerialPortIdentifier(unsigned long SerialIndex, char* PortId, unsigned long* BufferSize);
	 int  clGetSupportedBaudRates(void *SerialRef, unsigned int* BaudRates);
	 int  clSetBaudRate(void* SerialRef, unsigned int BaudRate);
	 int  clGetErrorText(int ErrorCode, char *ErrorText, unsigned int *ErrorTextSize);
	 int  clGetNumBytesAvail(void *SerialRef, unsigned int *NumBytes);
	 int  clFlushInputBuffer(void *SerialRef);
""")
#print(__file__)
import os
dn = os.path.dirname(os.path.realpath(__file__))
#print(dn)
## MAKE SURE THIS FILE IS AVAILABLE.....
lib = ffi.dlopen(os.path.join(dn,'clseremc.dll')) 

### ERROR CODES FROM terminal.h linux sample file....
#define CL_ERR_NO_ERR                           0
#define CL_ERR_BUFFER_TOO_SMALL                 -10001
#define CL_ERR_MANU_DOES_NOT_EXIST              -10002
#define CL_ERR_UNABLE_TO_OPEN_PORT              -10003
#define CL_ERR_PORT_IN_USE                      -10003
#define CL_ERR_TIMEOUT                          -10004
#define CL_ERR_INVALID_INDEX                    -10005
#define CL_ERR_INVALID_REFERENCE                -10006
#define CL_ERR_ERROR_NOT_FOUND                  -10007
#define CL_ERR_BAUD_RATE_NOT_SUPPORTED          -10008
#define CL_ERR_UNABLE_TO_LOAD_DLL               -10098
#define CL_ERR_FUNCTION_NOT_FOUND               -10099
errors = { 0             :"CL_ERR_NO_ERR                 ",         
            -10001       :"CL_ERR_BUFFER_TOO_SMALL       ",         
            -10002       :"CL_ERR_MANU_DOES_NOT_EXIST    ",         
            -10003       :"CL_ERR_UNABLE_TO_OPEN_PORT    ",         
            -10003       :"CL_ERR_PORT_IN_USE            ",         
            -10004       :"CL_ERR_TIMEOUT                ",         
            -10005       :"CL_ERR_INVALID_INDEX          ",         
            -10006       :"CL_ERR_INVALID_REFERENCE      ",         
            -10007       :"CL_ERR_ERROR_NOT_FOUND        ",         
            -10008       :"CL_ERR_BAUD_RATE_NOT_SUPPORTED",         
            -10098       :"CL_ERR_UNABLE_TO_LOAD_DLL     ",         
            -10099       :"CL_ERR_FUNCTION_NOT_FOUND     ",      }


bauddict = {9600:1,
        115200:16}


def checkerror(status):
    if status<0:
        print(errors[status])
        raise 
class euresysSerial:
    def __init__(self,port=0,baud=9600):
        SerialRefPtr = ffi.new("void **")
        status = lib.clSerialInit(port, SerialRefPtr)
        checkerror(status)
            
        self.ser = SerialRefPtr[0]
        self.setbaud(baud)

        self.size = ffi.new("unsigned long*",0) ### generic size

    def setbaud(self,baud=9600):
        status = lib.clSetBaudRate(self.ser, bauddict[baud])
        checkerror(status)

    def _write(self,pckt,timeout=1000):
        #Buffersize = len(pckt)
        BufferSize = ffi.new("unsigned long*",len(pckt))
        status = lib.clSerialWrite(self.ser, pckt, BufferSize, timeout);        
        

    def _read(self,num=1,timeout=1000):

        #size = TERMINAL_BUFFER_SIZE-1
        size = ffi.new("unsigned long*",num)

        ReadBuffer = bytes(128)
		
        status = lib.clSerialRead(self.ser, ReadBuffer, size, timeout)
        return ReadBuffer[:size[0]]

    def _waiting(self):
        waiting = ffi.new("unsigned int *")
        status = lib.clGetNumBytesAvail(self.ser, waiting)
        return waiting[0]

    def _wait(self,num):
        pass
        #if self._waiting()>=num:
        #    print('no need to wait')



    





if __name__ == "__main__":
    #ffibuilder.compile(target="nickeuresys.*",verbose=True)
    #ffibuilder.compile(verbose=False,debug=False)
    #ffibuilder.compile(verbose=False,debug=True)
    pass

    NumPorts = ffi.new("unsigned int*")

    status = lib.clGetNumSerialPorts((NumPorts))
    print(NumPorts[0],status)

    #NumPorts = ffi.new("unsigned int*")
    PortName = bytes(128)#b''*128#ffi.new("char[128]")
    #PortName = bytes(200)
    #print(len(PortName))
    size = ffi.new("unsigned long*",128)
    for i in range(NumPorts[0]):
        status = lib.clGetSerialPortIdentifier(i, PortName, size)
        print(" - Serial Index", (PortName[:size[0]]),status,size[0])

    SerialRefPtr = ffi.new("void **")
    status = lib.clSerialInit(0, SerialRefPtr)
    print(status)


#define CL_BAUDRATE_9600                        1
#define CL_BAUDRATE_19200                       2
#define CL_BAUDRATE_38400                       4
#define CL_BAUDRATE_57600                       8
#define CL_BAUDRATE_115200                      16
#define CL_BAUDRATE_230400                      32
#define CL_BAUDRATE_460800                      64
#define CL_BAUDRATE_921600                      128
    #status = lib.clGetSupportedBaudRates(SerialRefPtr, &SupportedBaudRate);
    status = lib.clSetBaudRate(SerialRefPtr[0], 16)
    print(status)