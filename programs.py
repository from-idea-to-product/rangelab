"""A small executable policy language. No dataset name, path, length, clock or frame size."""
import math, types

# Signal units and admissible boundaries, small enough for a human to audit.
LEVELS={
 'confirmed':(1.,), 'clarity':(.04,.06,.08,.1,.12,.14,.16,.18,.2),
 'swing':(.1,.12,.14,.16,.18,.2,.22,.25,.28,.30,.32,.35,.4),
 'shape':(.4,.5,.55,.6,.62,.64,.66,.68,.7,.72,.74,.76,.78,.8),
 'prominence':(.1,.14,.18,.22,.26,.3),
 'drop':(4.,5.,6.,7.,8.,9.,10.,12.),
 'native':(2.,3.,4.,5.,6.,7.,8.,10.,12.),
 'attack':(1.25,1.5,2.,3.,4.,6.,8.),
 'focus':(.005,.008,.01,.012,.015,.02,.025,.03),
 'fade':(2.,4.,6.,8.,10.,12.,14.),
 'local':(2.,3.,4.,5.,6.,7.,9.,12.),
 'contrast':(140.,160.,180.,190.,200.,210.,220.),
 'body_peak':(.04,.06,.08,.1,.12,.14,.16,.2),
 'detail':(1.,2.,3.,4.,5.,7.,8.)}
NEEDS={'swing':'swing','native':'native','tee':'drop'}

def source(program):
    if not 1<=len(program)<=6:raise ValueError('one to six decision rules')
    lines=['"""Generated on development data by RangeLab. Do not edit a frozen run."""',
           '', 'def decide(x):']
    for role,terms in program:
        if role not in NEEDS or NEEDS[role] not in terms or len(terms)>4:raise ValueError('invalid rule')
        atoms=[]
        for key,value in sorted(terms.items()):
            if key not in LEVELS or type(value) not in (int,float) or value not in LEVELS[key]:
                raise ValueError((key,value))
            atoms.append(f"x[{key!r}] >= {float(value)!r}")
        lines.extend(['    if '+' and '.join(atoms)+':','        return '+repr(role)])
    return '\n'.join(lines+['    return None',''])

def compile_policy(program):
    # Only generated source from fixed names and finite enumerated numbers is compiled.
    code=source(program)
    scope={'__builtins__':{}}
    exec(compile(code,'<rangelab-generated>','exec'),scope)
    return scope['decide']
def size(p):return sum(1+len(terms) for role,terms in p)

# Four competing structures. The subsequent stages write mutations using dev feedback.
SEEDS=[
 ('Union of motion and departure candidates',
  [('swing',{'swing':.18}),('tee',{'drop':4.})]),
 ('Require a local departure AND a compatible body peak',
  [('tee',{'drop':4.,'swing':.1})]),
 ('Trust a strong body peak, or require an attack with local departure',
  [('tee',{'drop':4.,'attack':1.25}),('swing',{'swing':.28})]),
 ('Recover visually coherent weak swings and small bright objects, with timing from an acoustic attack',
  [('tee',{'drop':4.,'attack':1.25}),
   ('native',{'native':6.,'attack':3.,'body_peak':.1}),
   ('swing',{'swing':.28}),('swing',{'swing':.12,'shape':.74}),
   ('tee',{'drop':7.,'focus':.02})]),
 ('Confirm tee departures by repeatable size or attack. Accept isolated motion and weak high-shape peaks',
  [('tee',{'drop':4.,'confirmed':1.}),
   ('native',{'native':6.,'attack':8.,'body_peak':.1}),
   ('swing',{'swing':.28}),('swing',{'swing':.12,'shape':.74}),
   ('swing',{'swing':.18,'clarity':.10})])]

# Evolved p0401 was accurate with audio but stopped using the repeatable
# departure signal. Retain the improved motion tests and reintroduce it.
SEEDS.append(('Require a consistent series of departures or a corroborating attack',
  [('swing',{'detail':4.,'swing':.22}),
   ('native',{'native':6.,'attack':8.,'body_peak':.1}),
   ('tee',{'drop':4.,'confirmed':1.}),
   ('swing',{'clarity':.04,'swing':.28}),
   ('swing',{'swing':.12,'shape':.74}),
   ('swing',{'swing':.18,'shape':.55,'clarity':.10})]))
