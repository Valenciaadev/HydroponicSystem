"""Copy sketch into disposable compile-only profiles. Synthetic pins are NOT wiring."""
from pathlib import Path
import argparse
import re
import shutil

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('target',type=Path)
    args=parser.parse_args()
    if args.target.exists(): raise SystemExit('Target exists; inspect it instead of overwriting.')
    source=Path(__file__).resolve().parents[1]/'arduino/HydroBoxNano'
    for profile in ('unconfigured','synthetic'):
        target=args.target/profile/'HydroBoxNano'
        target.mkdir(parents=True)
        for name in ('HydroBoxNano.ino','HardwareConfig.h','NanoRuntime.h','BootCounter.h'):
            shutil.copy2(source/name,target/name)
        if profile=='synthetic':
            path=target/'HardwareConfig.h'
            text=path.read_text()
            replacements={
                'PIN_BOMBA_AGUA':'2','PIN_VENTILADOR':'3','PIN_LAMPARA_LED':'4',
                'PIN_BOMBA_FLORA_MICRO':'5','PIN_BOMBA_FLORA_BLOOM':'6','PIN_BOMBA_FLORA_GROW':'7',
                'PIN_SENSOR_PH_ANALOGICO':'14','PIN_SENSOR_ORP_ANALOGICO':'15',
                'CABLEADO_Y_NIVELES_CONFIRMADOS':'true',
                'PH_ANALOGICO_CONFIRMADO_Y_CALIBRADO':'true','ORP_ANALOGICO_CONFIRMADO_Y_CALIBRADO':'true',
                'PH_PENDIENTE_POR_CUENTA_ADC':'0.01f','ORP_MV_POR_CUENTA_ADC':'1.0f',
                'IDENTIFICADOR_PLACA_PARA_BOOTS':'0x1234abcdUL',
            }
            for suffix in ('BOMBA_AGUA','VENTILADOR','LAMPARA_LED','BOMBA_FLORA_MICRO','BOMBA_FLORA_BLOOM','BOMBA_FLORA_GROW'):
                replacements['NIVEL_ACTIVO_'+suffix]='0'
                replacements['MAX_ENCENDIDO_'+suffix+'_MS']='2500UL'
            for name,value in replacements.items():
                text,count=re.subn(r'(\b'+re.escape(name)+r'\s*=\s*)[^;]+;',lambda m:m[1]+value+';',text)
                assert count==1,name
            path.write_text('// SYNTHETIC COMPILE ONLY. NEVER UPLOAD. NOT THE REAL WIRING.\n'+text)
    print('COMPILE_PROFILES_READY_NO_HARDWARE')

if __name__=='__main__': main()
