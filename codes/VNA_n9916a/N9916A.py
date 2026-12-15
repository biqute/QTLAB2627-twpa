import numpy as np
import pyvisa as pv 
import time
from abc import abstractmethod

# This is the class to control the N9916A Microwave Analyzer
class VNA():
    def __init__(self, ip_address, mode="NA"):
        '''
        
        '''
        mode = mode.strip().upper()
        if mode not in {"CAT", "SA", "NA"}:
            raise ValueError("Mode must be 'CAT', 'SA', or 'NA'")

        rm = pv.ResourceManager ()
        self._VNA = rm.open_resource("TCPIP0::"+ip_address+"::inst0::INSTR")
        self._VNA.write("*CLS")
        response = self._VNA.query(f"INST:SEL '{mode}'; *OPC?")
        if response[0] != '1':
            raise Exception(f"Failed to select {mode} mode")
        self.mode = mode


    def get_IDN(self):
        a = self._VNA.query("*IDN?") 
        print(a)
    
    def set_freq_minmax (self, min, max) :
        self._VNA.write(f'FREQ:STAR {min}')
        self._VNA.write(f'FREQ:STOP {max}')

        return self._VNA.query("*OPC?")

    def set_freq_center (self, center, span) :
        self._VNA.write(f'FREQ:CENT {center}')
        self._VNA.write(f'FREQ:SPAN {span}')

        return self._VNA.query("*OPC?")

    def set_points (self, num):
        if num<10000 :
            self._VNA.write(f'SWE:POIN {num}')
        else :
            raise ValueError("The number of points must be lower than 10000")
        
        return self._VNA.query("*OPC?")

    
    def set_average (self, aver):
        if aver<10000 :
            self._VNA.write(f'AVER:COUN {aver}')
        else :
            raise ValueError("The average must be lower than 10000")
        
        return self._VNA.query("*OPC?")
        
    def set_power (self, pow):
        if pow<=3 :
            self._VNA.write(f'SOUR:POW {pow}')
        else :
            raise ValueError("The source power must be lower than 3")
        
        return self._VNA.query("*OPC?")
    
    def set_sweep_time (self, time):
        if time<=4 :
            self._VNA.write(f'SWE:TIME {time}')
        else :
            raise ValueError("The sweep time must be lower than 4")
        
        return self._VNA.query("*OPC?")

    def one_sweep(self):
        self._VNA.write("INIT:IMM")
        
    def get_data(self, Sij="S21"):
        if self.mode == "SA":
            raise RuntimeError(
                "S-parameter data is not available in SA mode; use get_spectrum()."
            )
        
        self._VNA.write(f"CALC:PAR:DEF {Sij}")
        self._VNA.write("FORM ASC")
        #self._VNA.write("INIT:CONT OFF") # Disabilita lo sweep continuo
        self._VNA.query("*OPC?")

        #self._VNA.wait
        # Dati formattati (Reale, Immaginario)
        data_string = self._VNA.query("CALC:DATA:SDATA?")
        data = np.array(list(map(float, data_string.split(","))))
        freqs_string = self._VNA.query("SENS:FREQ:DATA?")
        freqs = np.array(list(map(float, freqs_string.split(","))))

        
        real = np.array(data[0::2])
        imag = np.array(data[1::2])
        freqs = np.array(freqs) 
        self._VNA.write("INIT:CONT ON")

        return freqs, real, imag


    def get_spectrum(self):
        """Acquire the SA trace and return frequency (Hz) and trace values."""
        if self.mode != "SA":
            raise RuntimeError("Spectrum trace acquisition requires SA mode.")

        self._VNA.write("FORM:DATA ASC")
        self._VNA.query("INIT:IMM;*OPC?")

        trace_string = self._VNA.query("TRACE:DATA?")
        trace = np.array([float(value) for value in trace_string.split(",")])
        if trace.size == 0:
            raise ValueError("The FieldFox returned an empty SA trace.")

        start_hz = float(self._VNA.query("FREQ:STAR?"))
        stop_hz = float(self._VNA.query("FREQ:STOP?"))
        if stop_hz < start_hz:
            raise ValueError("The SA stop frequency is below the start frequency.")

        frequencies = np.linspace(start_hz, stop_hz, trace.size)
        return frequencies, trace


    def save_vna_data(self, filename, freqs, real, imag):

        # 1. Combiniamo Reale e Immaginario nel vettore complesso S21
        S21_complex = real + 1j * imag
        
        # 2. Estraiamo Ampiezza (signal) e Fase in radianti (phase)
        signal = np.abs(S21_complex)
        phase = np.angle(S21_complex)
        
        # 3. Salviamo i dati indicando esplicitamente le chiavi 'freq', 'signal' e 'phase'
        # Questo farà in modo che la funzione safe_load_npz del tuo script le riconosca subito.
        np.savez(filename, freq=freqs, signal=signal, phase=phase)
        
        print(f"File salvato con successo: {filename} ({len(freqs)} punti)")
        
        
        
    def save_vna_data2(self, filename, freqs, real, imag):
        import numpy as np # Assicurati che numpy sia importato

        # 1. Combiniamo Reale e Immaginario nel vettore complesso S21
        S21_complex = real + 1j * imag
        
        # 2. Estraiamo Ampiezza (signal) e Fase in radianti (phase)
        signal = np.abs(S21_complex)
        phase = np.angle(S21_complex)
        
        # 3. Creiamo l'array strutturato (Structured Array) esattamente come lo vuole il fit
        # Definiamo il tipo di dato (dtype) complesso con i nomi richiesti
        dt = np.dtype([('freq', '<f8'), 
                       ('signal', '<f8'), 
                       ('phase', '<f8'), 
                       ('error_signal', '<f8'), 
                       ('error_phase', '<f8')])
        
        # Creiamo un array vuoto con questa struttura, lungo quanto i nostri dati
        structured_data = np.zeros(len(freqs), dtype=dt)
        
        # Riempiamo l'array strutturato
        structured_data['freq'] = freqs
        structured_data['signal'] = signal
        structured_data['phase'] = phase
        # I campi 'error_signal' ed 'error_phase' rimangono a zero, 
        # dato che nel mock non calcoliamo l'errore punto per punto.
        
        # 4. Salviamo l'array strutturato in un file .npz usando un dizionario.
        # Spesso questi vecchi script si aspettano che la chiave sia '0' o 'arr_0'
        # Usare '0' nel dizionario simula il comportamento di default o specifico.
        np.savez(filename, **{'0': structured_data}) 
        
        print(f"File salvato con successo NEL NUOVO FORMATO STRUTTURATO: {filename} ({len(freqs)} punti)")
    

    ##### NEW FUNCTIONS #####



    def sweep(self):
        """Perform a frequency sweep measurement considering averaging and sweep mode."""
        #self.clear_average() #cancel if not useful
        self.autoscale()
        if self.continuous:
            meas_time = self.sweep_time * self.average
            time.sleep(meas_time)
            print(f"Single measurement completed in {self.sweep_time:.2f} seconds.")
            print(f"Total measurement time with averaging: {meas_time:.2f} seconds.")
            return
        if self.average_mode == "SWE":
            for _ in range(self.average):
                self.write_and_hold("INIT:IMM")
          
            return
        if self.average_mode == "POINT":
            self.write_and_hold("INIT:IMM")
           
            return
        raise RuntimeError(
            f"Bad combination of average mode {self.average_mode} and number {self.average}."
        )

        #if something doesn't work we don't know why...pls be careful while touching the code
    
    
    @property
    def sweep_time(self) -> float:
        """Time to complete a measurement sweep."""
        return float(self._VNA.query("SWE:TIME?"))
    
    @property
    def average(self) -> int:
        """The number of sweep averages."""
        return int(self._VNA.query("AVER:COUN?"))

    @average.setter
    def average(self, n_avg: int):
        n_avg = self._VNA.validate_range(n_avg, 0, 100)
        self.write(f"SENSE:AVER:COUN {n_avg}")

    @property
    def clear_average(self):
        """Reset averaging."""

    @property
    def continuous(self) -> bool:
        """Acquisition mode."""
        return self._VNA.query("INIT:CONT?") != "0"

    @continuous.setter
    def continuous(self, status: bool):
        self.write_and_hold(f"INIT:CONT {int(status)}")

    @abstractmethod
    def autoscale(self):
        """Autoscale selected trace."""

    def write_and_hold(self, command: str):
        """Write a command and wait for the operation to complete."""
        self._VNA.write(command)
        self._VNA.query("*OPC?")
