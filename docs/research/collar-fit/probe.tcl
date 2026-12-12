# From the repository root: DRAWEXE -b -f docs/research/collar-fit/probe.tcl
# OCCT's STEP reader may enumerate solids differently across releases.
pload ALL
stepread hardware/collar/cad/collar-v1-full.step collar *
explode collar_1 So
foreach solid [directory collar_1_*] {
    regexp {Mass : *([0-9.e+\-]+)} [vprops $solid] -> volume
    puts [format "%-12s volume=%10.1f mm3  bounds=%s" $solid $volume [bounding $solid]]
    if {abs($volume - 546440) < 2} {set housing $solid}
    if {abs($volume - 24200) < 1} {set tracker $solid}
}
bcommon overlap $housing $tracker
puts "Housing intersection with Wio envelope [vprops overlap]"
exit
