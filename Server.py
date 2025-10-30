'''
Title: Server_Rand_Data.py
Description: 
    - Creates a local server to run on PC to interface with Client_Rand_Data.py
    - Generates random data frame and sends it to client program for Queueing/Processing using PC internal TCP Socket Communication
    - Stop, Continue, Edit menu in terminal for controlling "ethernet" communication
Instructions:
    - Run "python Server_Rand_Data.py" in one terminal window (run this before the client side)
Author: Uri Kaufman
Date: 09/09/2025
'''
##========================================================= SIMULATION SETUP =========================================================##

##----Import Libraries----##
import random #For random array generation
import socket #For TCP socket comms
import time #For sleep
import threading #For Parallel threading
from datetime import datetime

##----Define Parameters----##
PACKET_SEND_SIZE = 10 #Packet size in Bytes #200
MAX_PACKET_RECV_SIZE = 1024 #Max size read in at a time (in bytes)
ETHERNET_RATE = 1 #Num packets to be sent from WIG to V71 per sec
NUM_BITS_IN_BYTE = 8
UART_MSG_BYTE_SIZE = 2 #2 bytes store [0,65535]
TERMINATE_MSG = 'TERMINATE_ERROR'

HOST = '127.0.0.1'  # Local host IP address
DEFAULT_ETH_PORT = 30000 # Default server ethernet port (before changing)
UART_PORT = 65432 # Port to listen on (can pick any unused port in range (1024, 65535]))

##----Define Functions----##
def Generate_rand_array(array):
    array[:] = [random.randint(0, 2**NUM_BITS_IN_BYTE-1) for _ in range(PACKET_SEND_SIZE)]#Array of random numbers from [0,255] (ints which can be stored in 1 byte)

##========================================================= DEFINING SIMULATING FUNCTIONS =========================================================##

def ETH_server_comms():
    """Simulates server sending ethernet packets using TCP py sockets."""
    try:
        while True:
            ##----- Use socket to communicate -----##
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            ## Create TCP Socket
                print("Assigning new Ethernet server port number...")
                #Assign host address and port to socket
                s.bind((HOST, ETH_server_port[0]))
                #Listen for new connections and connect
                print("Waiting for Ethernet client...")
                s.listen() #Socket in listening mode
                conn, addr = s.accept() #Blocks code and waits until client connects
                # Reset event flag to FALSE
                ETH_reconfig_event.clear()
                print(f"\033[38;5;208m Success! Ethernet listening on address: \033[36m{HOST}:{ETH_server_port[0]}\033[0m")
            ## Send packet to client and receive confirmation msg
                with conn:
                    while not terminate_error_event.is_set():
                        #If ethernet reconfig protocol activated, reconfig ethernet
                        if ETH_reconfig_event.is_set():
                            #Notify user
                            print(f'\nNew Ethernet socket port # requested: {ETH_server_port[0]}. Closing current socket...')
                            #Close current port
                            s.close()
                            # Exit loop to reconfig socket
                            break
                        elif ETH_cont_event.is_set(): #Normal comms resume
                            time.sleep(1/ETHERNET_RATE)#To simulate ethernet transmission rate
                            #print(f"Timestamp: {datetime.now()} \n")
                            #Send rand frame packet
                            Generate_rand_array(rand_frame)
                            conn.sendall(bytes(rand_frame))
                            #Receive msg from client
                            data = conn.recv(MAX_PACKET_RECV_SIZE)
                            if TERMINATE_MSG in data.decode(): #Received terminate msg from client
                                print('\n')
                                print("TERMINATE message received from client. Terminating program")
                                terminate_error_event.set() #Activate terminate event
                                time.sleep(1)
                        else:# "Pausing ethernet"
                            pass
                        # print('Ethernet communications stopped - requested by user.')
    except KeyboardInterrupt:
        pass

def UART_server_comms():
    """
    Simulates server sending "UART" bytes using TCP py sockets.
    Only sends bytes when given input from user.
    """
    while True:
        ##----- Use socket to communicate -----##
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        ## Create TCP Socket
            #Assign host address and port to socket
            s.bind((HOST, UART_PORT))
            #Listen for new connections and connect
            s.listen() #Socket in listening mode
            print(f"UART listening on address: {HOST}:{UART_PORT}")
            conn, addr = s.accept() #Blocks code and waits until client connects

        ## Read in UART command from terminal and send through to client
            with conn:
                print(f"UART connected to Client Port: \033[36m{addr}\033[0m") #Display successful connection
                while True:
                    #User to select command
                    cmd = input("Enter Ethernet comms command (\033[31mStop = 'S', \033[32mContinue = 'C', \033[34mEdit server port = 'E'\033[0m): ")
                    match cmd:
                        case 'S': # Stop Ethernet comms
                            ETH_cont_event.clear()
                            continue
                        case 'C': # Continue ethernet comms
                            ETH_cont_event.set()
                            continue
                        case 'E': # Edit server port
                            UART_msg = int(input("\033[34m(E)\033[0m => Enter new ethernet server port number (must be in range (1024, 65535] ): \033[0m"))
                            print('\n')
                            # Set new server port #, send it to client and instruct ETH_thread to re-config
                            if UART_msg:
                                ETH_server_port[0] = UART_msg
                                conn.sendall(UART_msg.to_bytes(UART_MSG_BYTE_SIZE, 'big'))
                                ETH_reconfig_event.set() # Set event flag to TRUE
                                time.sleep(1)#To give ETH sockets time to re-connect before re-initating UART comms
                                break
                        case _:
                            print("Invalid command received. Try again.")
                            continue
                    #Receive msg from client
                    data = conn.recv(MAX_PACKET_RECV_SIZE)

##========================================================= STARTING SIMULATION - Main Thread =========================================================##
rand_frame = []#Frame to send
ETH_server_port = [DEFAULT_ETH_PORT] #Set server TCP port to preset value (using list to store single num as lists are mutable)

##----- Initiate TERMINATE_ERROR thread event -----##
terminate_error_event = threading.Event() #Any thread can terminate main thread if they reaches critical error
                                          #All threads are daemon=true, therefore will be cut when main thread is terminated

##---- Initiate CONTINUE ethernet comms command ----##
ETH_cont_event = threading.Event()
ETH_cont_event.set()#Initialise as TRUE - start running

##----- Initate "re-config ethernet" thread event -----##
ETH_reconfig_event = threading.Event()

##----- Initate and run Ethernet server sim thread -----##
ETH_server_thread = threading.Thread(target=ETH_server_comms, daemon=True)
ETH_server_thread.start()

##----- Initate and run UART comms server sim thread -----##
UART_comms_thread = threading.Thread(target=UART_server_comms, daemon=True)
UART_comms_thread.start()

##---- Delay block to keep program running whilst threads initiate and run ----## 
    #Prevent main thread from exiting/terminating
try:
    while True:
        #Do nothing - other threads will do the actual simulation
        time.sleep(1)
        if terminate_error_event.is_set():
            break #Exit loop to terminate main thread
    #Allow user to terminate with Ctrl + C
except KeyboardInterrupt:
    print("Program Terminated by User. Done.")

##========================================================== NOTES ===================================================================##
# - If SPI or Ethernet rates set too high, client may terminate before they can sync up and terminate together (or vice versa). This will throw a 'lost connection'
# error in terminal but does not affect functionality

# In order to edit the server port, the ethernet comms must be active
