'''
Title: Client_Rand_Data.py
Description: 
    - Creates a local server to run on PC to interface with Server_Rand_Data.
    - Receives data frame from server program using PC internal TCP Socket Communication. After receiving frame it:
        - Queues data frames
        - Prints out timestamped packet and queue status update
        - Switches server port (TCP port it listens to for ethernet packets) upon UART request (see below)
    - Packets are popped out of queue (oldest first) at fixed rate SPI_RATE to simulate outgoing SPI comms
    - "Serial UART" comms received to dynamically config ethernet. UART comms are simulated as TCP socket comms
    - When Queue storage is full, terminates program and sends TCP msg to server to terminate it also.
Instructions:
    - In seperate terminal to server side, run "python Client_Rand_Data.py"
        - Note: ETH_PACKET_RECV_SIZE should be the same value in both client and server scripts under normal operation
    - CTRL+C in client terminal window to kill program
Author: Uri Kaufman
Date: 09/09/2025
'''
##========================================================= SIMULATION SETUP =========================================================##

##---- Import Libraries ----##
import math #For math.floor()
import socket #For TCP socket comms
import time #For delays
import threading #For Parallel threading
from datetime import datetime #For displaying system time

##---- Define Parameters ----##
ETH_PACKET_RECV_SIZE = 10 #Packet size in Bytes #200
V71_RAM_SIZE = 200 #Size of SDRAM on V71 Board 2_000_000
MAX_NUM_QUEUES = math.floor(V71_RAM_SIZE/ETH_PACKET_RECV_SIZE) #Maximum number of queues available in V71
SPI_RATE = 0.1 #Transfer rate of V71-Manager SPI (packages / sec)
NUM_BITS_IN_BYTE = 8

HOST = '127.0.0.1'  # Server's IP address (can replace with server's hostname if applicable)
DEFAULT_ETH_PORT = 30000 # Default/Initial Port used by server to send ETHERNET mgs
UART_PORT = 65432 # Port used by server to send "UART" msgs

UART_RECV_SIZE = 2 #Num bytes to receive in single "UART" packet

##---- Define Command Functions ----##
def Pop_SPI_out():
    """Pop out SPI packets at given rate"""
    while True:
        time.sleep(1/SPI_RATE)#To simulate SPI sending rate
        if len(V71_storage):
            #Send_SPI_out(V71_storage)
            V71_storage.pop(0)
        #If V71 storage is empty, continue (go on to receive more packets in)

##========================================================= DEFINING SIMULATING FUNCTIONS =========================================================##

def UART_comms():
    """Simulates receiving UART commands using TCP py sockets. The UART commands instruct dynamic set-up of ethernet comms."""
        ##----- Use TCP socket to communicate -----##
    while True:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            time.sleep(1)
            #Connect to UART host server and port
            s.connect((HOST, UART_PORT))
            print(f'Listening to UART server at {HOST}:{UART_PORT}')
            #Send successful connect msg to server
            s.sendall(b'Hello, UART server!')

        ## Receive "UART" commands from server
            while not terminate_error_event.is_set():
                UART_data = s.recv(UART_RECV_SIZE)
                UART_data_int = int.from_bytes(UART_data, byteorder='big') #Convert bytes to int
                s.sendall(b'Received UART - From Client')
                if UART_data_int:
                    #Activate ethernet reconfig event
                    ETH_reconfig_event.set()
                    #Save new port value
                    ETH_server_port[:] = [UART_data_int]
                    #Break out of inner while loop to allow UART socket to re-connect
                    time.sleep(1)
                    break


def ETH_comms():
    """Simulates transceiving ethernet comms using py sockets, queueing packets, and popping packets out at set SPI rate."""
    try:
        while True:
            ##----- Use TCP socket to communicate -----##            
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                time.sleep(1)
            ## Connect to Ethernet Server Socket
                print('Opening new socket...')
                #Connect to host server and port
                s.connect((HOST, ETH_server_port[0])) 
                #Send successful connect msg to server and notify user
                s.sendall(b'Hello, Server!')
                print(f'Socket opened with server port #: {ETH_server_port}')
                # Reset event flag to FALSE
                ETH_reconfig_event.clear()

            ## Receive packet from server and send confirmation msg
                while True:
                    #If ethernet reconfig protocol activated, reconfig ethernet
                    if ETH_reconfig_event.is_set():
                        #Notify user
                        print(f'New socket port # requested: {ETH_server_port[0]}. Closing current socket...')
                        #Close current port
                        s.close()
                        # Exit loop to reconfig socket
                        break                        
                    else:#Resume normal operation
                        data = s.recv(ETH_PACKET_RECV_SIZE)
                        data_list = list(data) #Converts byte format to int list
                        print(f"\033[33mTimestamp: \033[0m{datetime.now()} \n \033[38;5;208m Data Received:\033[0m {data_list} ]")
                        s.sendall(b'Received - From Client ')
                        # Verify received entire packet
                        if len(data_list) < ETH_PACKET_RECV_SIZE:
                            print("WARNING: Most recent packet was received incomplete")
                            #Tell server that packet was not received properly
                            s.sendall(b' WARNING: Last packet was received incomplete!')
                        # Reaction to server sending more than a packet's worth of data at once 
                        # NOTE: This should never happen as s.recv() only reads in max ETH_PACKET_RECV_SIZE bytes at once
                        elif len(data_list) > ETH_PACKET_RECV_SIZE:
                            print("WARNING: Received packet exceeded defined size. Packet queued anyway")
                            s.sendall(b' WARNING: Packet received exceeded defined size of ' + bytes(ETH_PACKET_RECV_SIZE) + 'Bytes!')

                        ## Check and queue packets accordingly
                        # If packet empty, send out zero to manager and read-in next packet. Else, read packet into queue
                        # if not data_list:# If empty
                        #     #SEND BIT 0 OUT - NOT YET IMPLEMENTED
                        #     continue
                        else:
                            # Insert new packets into Queue. If queue full, alert user and break
                            if len(V71_storage) < MAX_NUM_QUEUES:
                                V71_storage.append(data_list)
                            else:
                                data = s.recv(ETH_PACKET_RECV_SIZE)
                                s.sendall(b'TERMINATE_ERROR')
                                print("ERROR: Queue Limit Reached! Most recent packet not queued.")
                                print("TERMINATING PROGRAM")
                                terminate_error_event.set() #Terminate program
                                break
                        #Print queue list status
                        print("Queue Storage Status:")
                        print("[" + "\033[32m|"*len(V71_storage) + "_"*(MAX_NUM_QUEUES - len(V71_storage)) + f"\033[0m]\033[36m<# Queues:{len(V71_storage)}>\033[0m")
                        print("[" + "\033[32m|"*len(V71_storage) + "_"*(MAX_NUM_QUEUES - len(V71_storage)) + f"\033[0m]\033[36m<# Packets in Queue:{len(V71_storage)}>\033[0m")
                        print("\033[35m-*-*-*-*-*-*-*-*-*-*-*-*-*-*-*-*-*-*-\033[0m\n")
    except KeyboardInterrupt:
        pass

##========================================================= STARTING SIMULATION - Main Thread =========================================================##
#Initiate "V71 storage" to store packet queues
V71_storage = []
ETH_server_port = [DEFAULT_ETH_PORT] #Set server TCP port to preset value (using list to store single num as lists are mutable)

##----- Initiate TERMINATE_ERROR thread event -----##
terminate_error_event = threading.Event() #Any thread can terminate main thread if they reaches critical error
                                          #All threads are daemon=true, therefore will be cut when main thread is terminated

##----- Initate "re-config ethernet" thread event -----##
ETH_reconfig_event = threading.Event() #Initiated to FALSE by default


##---- Initiate and run thread to read-in "UART" ethernet-control commands ----##
UART_comms_thread = threading.Thread(target=UART_comms, daemon=True)
UART_comms_thread.start()

##---- Intiate and run thread to constantly read in ethernet data ----##
ETH_comms_thread = threading.Thread(target=ETH_comms, daemon=True)
ETH_comms_thread.start()

##----- Initate and run timing thread to pop packet out to SPI at given rate -----##
SPI_out_thread = threading.Thread(target=Pop_SPI_out, daemon=True)
SPI_out_thread.start()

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

##========================================================= NOTES =========================================================##
