import time
import atexit

from . import curve_a_vs_b

class DACADCCurve (curve_a_vs_b.PieceWise):
    """Init with the `instrument` and the channels.
    To acquire a dac-to-adc table: .acquire()
    To acquire and save: .acquire_and_save()
    Examine .error after: tells you if the data is unusable

    To load: .load()
    Examine .error after: tells you if the data is unusable

    After acquire or load:
    To invert: dac_value = .dac_for_mA(some_mA)
    """

    Intervals = 24 # but we do 4x during the first 1/6 of range
    # Definitely shows effects of heating: dac results in higher mA measures
    # This is a crude cool-down between measures
    CoolDownTime = 1.5 # secs, proportional to max_dac

    def __init__(self, instrument, dac_channel, adc_channel):
        self.dac_channel = dac_channel # e.g. 'a'
        self.adc_channel = adc_channel # e.g. 0

        super().__init__(name = "dac_adc_excitation_{dac_channel}{adc_channel}")

        self.error = 'None' # till there is

        def want(name):
            # the sensor by name, should be in `instrument`
            exists = [x for x in instrument.sensors_present if x.pn==name]
            if exists:
                return exists[0]
            else:
                print(f"❌ no '{name}'")
                return None
            
        self.dac = want('mcp4728')
        self.fiveV = want('tps61023')
        self.adc = want('ads1015')

    def interval(self, min_dac, max_dac, last_dac):
        if (last_dac-min_dac) < (max_dac - min_dac)/6:
            return 4 * self.Intervals
        else:
            return self.Intervals

    def acquire(self):
        if not self.dac or not self.fiveV or not self.adc:
            print("❌ Can't dac_adc_curve.py acquire: need dac, 5v, and adc")
            return

        self.init_led()

        max_dac = (1<<16) - 1
        last_mA = 0.0
        def till_maxed_out(mA):
            nonlocal last_mA

            if mA >= last_mA:
                last_mA = mA
                print(f"   move lower: {last_mA}")
                return False # move lower
            else:
                print(f"   move higher: {last_mA}")
                return True # move higher

        """
        print("# Find max")
        max_dac = self.find_extreme(max_dac, till_maxed_out) + 1
        print("# Find min")
        min_dac = self.find_extreme(max_dac, lambda v : v <= 0.0)
        """

        #min_dac,max_dac = 12442,23952
        min_dac,max_dac = 12383,23888

        last_dac = min_dac

        delta_range = max_dac - min_dac
        print(f"## Acquire DAC->ADC {min_dac}..{max_dac}")

        measures = {} # at every interval

        # we actually step by a float
        v_f = min_dac
        step = 0
        last_v = None
        while v_f <= max_dac:
            v = int(v_f)
            new_mA = self.dac_and_read( v, max_dac )
            if last_v is not None and measures[ last_v ] == new_mA:
                pass # don't record same adc->dac
            else:
                measures[ v ] = new_mA
                print(f"  # measure {v} = {measures[ v ]} d{step}")
                last_v = v

            if v_f == max_dac:
                break

            step = delta_range / self.interval(min_dac,max_dac, v)
            v_f += step
            if v_f > max_dac:
                v_f = max_dac

        print(f"# Measures {self.print_measures(measures)}")

    def print_measures(self, measures):
        last_adc_value = 0
        last_mA = 0
        print("adc d_adc dac-mA d_dac adc/mA")

        for i,adc_value in enumerate(sorted(measures.keys())):
            mA = measures[adc_value]
            if i==0:
                print(f"{adc_value} {0} {mA} {0} {0}")
            else:
                d_adc = adc_value - last_adc_value
                d_mA = mA - last_mA
                print(f"{adc_value} {d_adc} {mA} {d_mA} {d_adc/d_mA}")

            last_adc_value = adc_value
            last_mA = mA
        
    def dac_and_read(self, dac_value, max_dac):
        print(f"dac and read {dac_value}... sleep {dac_value/max_dac}")
        time.sleep( self.CoolDownTime * (dac_value/max_dac) )
        
        # turn on dac
        self.dac.set(self.dac_channel, dac_value)
        # measure current
        self.adc.read()
        self.dac.set(self.dac_channel, 0)

        #gain, *values = self.adc.values
        volt = self.adc.voltage[0]
        mA = int(round(volt*1000,1))
        return mA

    def cleanup(self):
        if self.fiveV:
            self.fiveV.disable()
        """
        if self.dac:
            self.dac.set(self.dac_channel, 0)
        """
        print(f"# CLEANUP {self.__class__.__name__}")

    def init_led(self):
        atexit.register(self.cleanup)
        self.fiveV.enable()
        self.dac.set(self.dac_channel, 0)

    def find_extreme(self, max_v, low_fn):

        range = {'a':0, 'b':max_v}

        v = None # test after

        while (True):
            test_v = int((range['a'] + range['b'])/2)

            if range['a'] == range['b']:
                break
            
            v = self.dac_and_read( test_v )
            print(f"# Tried {test_v}/{range} : {v}")

            if low_fn(v):
                if (range['b']-1) == range['a']:
                    break
                range['a'] = test_v
            else:
                if (range['b']-1) == range['a']:
                    break
                range['b'] = test_v

        if range['b'] == max_v or range['a'] == 0:
            self.error = f"Failed to find 0 for dac at {range}"
        return test_v
            

def acquire(instrument, dac_channel, adc_channel):
    o = DACADCCurve(instrument, dac_channel, adc_channel)
    o.acquire()
    return o
