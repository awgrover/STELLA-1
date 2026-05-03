print("✅ Loading dev_tools module")
import supervisor, sys

Loop = [] # things to call in loop

say_prompt = True
def loop(instrument):
    global say_prompt

    for l in Loop:
        l()

    if supervisor.runtime.serial_bytes_available:
        say_prompt = True # for next time
        all_cli = input()
        if all_cli == '':
            return

        commands = [x.lstrip() for x in all_cli.split(';')]

        for cli in commands:
            x = [x.strip() for x in cli.split(' ',1)]
            if len(x) != 2:
                x.append(None)
            command,args = x

            if command in Commands:
                Commands[command][0](command, instrument, args)
            else:
                print(f"What? '{command}'")
                do_help(None, instrument, None)

    elif say_prompt:
        say_prompt = False
        sys.stdout.write("❓ ")

Commands = {}
import re
def dyncmd(help_text):
    # add the function to the dynamic command list:
    #   { name: fn }
    def decorator(func):
        Commands[re.sub(r'_','-', re.sub(r'^do_','', func.__name__))] = [ func, help_text ]
        return func
    return decorator

def want(instrument, klass):
    dev = [x for x in instrument.sensors_present if x.__class__.__name__ == klass or x.pn == klass]
    if len(dev) == 0:
        print(f"No '{dev}' in sensors_present")
        return None
    return dev[0]

@dyncmd("--- [a..d v]  # status, or Set the DAC's value: 0-65535")
def do_dac(cmd, instrument, args):
    dac = want(instrument, 'MCP4728_Quad_DAC')
    if not dac:
        return

    args = args.split(' ') if args is not None else []
    if len(args) != 2 and len(args) != 0:
            print(f"What? {cmd} {args}")
            do_help(None, instrument, 'dac')
            return

    if len(args) == 2:
        channel,value = args 
        if channel not in ('a','b','c','d'):
            print(f"What? {cmd} {args}")
            do_help(None, instrument, 'dac')
            return
        try:
            value = int( value )
        except ValueError:
            print(f"value must be an int 0..65535")
            do_help(None, instrument, 'dac')
            return

        dac.set(channel, value)

    print(f"dac channels {dac.values}")

@dyncmd("--- [on|off|t|f|+|-|y|n] # status, or turn 5v on/off")
def do_5v(cmd, instrument, args):
    dev = want(instrument, 'Supply_5V')
    if not dev:
        return

    if args is not None:
        if args in ['on','t','+', 'y']:
            dev.enable()
        elif args in ['off','f','-', 'n']:
            dev.disable()
        else:
            print(f"What? {cmd} {args}")
            do_help(None, instrument, '5v')
            return

    dev.read()
    print(f"5v is {dev.enable_5V.value} @ {dev.counts} {dev.voltage}V")
    return

@dyncmd("--- [0..3]  # read led ADC [channel x]")
def do_adc(cmd, instrument, args):
    dev = want(instrument, 'ads1015_12_Bit_ADC')
    if not dev:
        return

    dev.read()
    gain, *rest = dev.values

    if len(args) == 1:
        try:
            i = int(args[0])
            if i<0 or i>3:
                raise ValueError(args[0])
        except ValueError:
            print(f"channel must be an 0..3")
            do_help(None, instrument, 'adc')
            return
        print(f"ADC {gain}x {rest[i*2]:5d} {rest[i*2+1]}V") 
        

    else:
        print(f"ADC gain {gain}")
        print(f"    # raw/voltage")
        for raw,volt in zip( rest[0::2], rest[1::2] ):
            print(f"    {raw:6d} : {volt}")

import os
@dyncmd("--- [globs]  # list files")
def do_ls(cmd, instrument, args):
    args = args.split(' ') if args is not None else []
    args = [x.strip() for x in args]
    if len(args) == 0:
        args = ['/sd']

    for path in args:
        if not path.startswith('/'):
            path = '/sd/' + path 

        try:
            isdir = os.stat( path )[0] & 1<<14
        except OSError as e:
            if 'No such' in str(e):
                print(f"# No such: '{path}'")
                return
            raise e

        if os.stat( path )[0] & 1<<14:
            print(f"# {path}")
            for fname in sorted(os.listdir(path)):
                fs = os.stat(f"{path}/{fname}")
                d = 'd' if fs[0] & 1<<14 else ' '
                size = fs[6]
                mtime = fs[8]
                print(f"{d} {size:5d} {mtime:10d} {fname}")
        else:
            parts = path.split('/')
            leaf = parts.pop()
            dir = '/'.join(parts)
            print(f"# path: '{dir}' / '{leaf}'")
            print("File")

                
@dyncmd("--- filename  # print file, default relative to /sd")
def do_cat(cmd, instrument, args):
    args = args.split(' ') if args is not None else []
    if len(args) != 1:
        print("Need a file path")
        return

    path = args[0]
    if not path.startswith('/'):
        path = f"/sd/{path}"

    try:
        with open(path,'r') as fh:
            for l in fh:
                sys.stdout.write(l)
    except OSError as e:
        print( e )

@dyncmd("--- # acquire a curve for dac->adc")
#def do_t_dac2adc(cmd, instrument, args):
def do_t(cmd, instrument, args):
    from software_modules import dac_adc_curve

    o = dac_adc_curve.DACADCCurve(instrument, 'a', 0)
    o.acquire_and_save()
    print(f"# Errors: {o.error}")

@dyncmd("--- # acquire-and-save a curve for dac->adc")
def do_ts(cmd, instrument, args):
    from software_modules import dac_adc_curve

    o = dac_adc_curve.DACADCCurve(instrument, 'a', 0)
    print( o.acquire_and_save() )
    print(f"# Errors: {o.error}")

@dyncmd("--- [ mA ... ] # load a curve for dac->adc, and give dac for mA")
def do_tl(cmd, instrument, args):
    from software_modules import dac_adc_curve

    o = dac_adc_curve.DACADCCurve(instrument, 'a', 0)
    o.load()
    print(f"# Errors: {o.error}")
    m = o.measures
    m_min,m_max = min(*m.keys()), max(*m.keys())
    print(f"# a range {m_min}..{m_max} : {m[m_min]}..{m[m_max]}")

    args = args.split(' ') if args is not None else []
    for mA in args:
        try:
            mA = int(mA)
        except ValueError:
            print(f"# Not an int: '{mA}'")
            continue
            
        print( o.invert( mA ) )

@dyncmd("--- # run the file-download page")
def do_ww(cmd, instrument, args):
    do_wifi('x', instrument, [])
    from software_modules import sd_httpd
    sd_httpd.initialize()
    if sd_httpd.loop not in Loop:
        Loop.append( sd_httpd.loop )

@dyncmd("--- # run ntp")
def do_ntp(cmd, instrument, args):
    do_wifi('x', instrument, [])
    from software_modules import ntp
    ntp.initialize(instrument)
    if ntp.loop not in Loop:
        Loop.append( ntp.loop )

@dyncmd("--- # run ntp")
def do_mdns(cmd, instrument, args):
    do_wifi('x', instrument, [])
    from software_modules import mdns
    mdns.initialize(f"stella-{instrument.uid}")
    if mdns.loop not in Loop:
        Loop.append( mdns.loop )

@dyncmd("--- # connect wifi")
def do_wifi(cmd, instrument, args):
    from software_modules import wifi as inet_lan
    print(f"Wifi was {inet_lan.is_connected()}")
    Loop.append( inet_lan.loop )

@dyncmd("--- # battery voltage/%")
def do_battery(cmd, instrument, args):
    from software_modules import every
    battery = want(instrument, 'max1704x') or want(instrument, 'lc709203f')
    say_battery = every.Every(10)
    def p_bat():
        if say_battery():
            battery.read()
            print("Battery: {} {}% ".format(*battery.values))
    Loop.append( p_bat )

@dyncmd("--- # list commands")
def do_help(_, instrument, which):
    if which is None:
        print("# cmd[; cmd]...")
    for c in sorted(Commands.keys()):
        if which is not None and c != which:
            continue
        print(f"{c:10s} : {Commands[c][1]}")
