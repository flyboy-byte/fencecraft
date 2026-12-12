# From the repository root: DRAWEXE -b -f docs/research/collar-fit/probe.tcl
# Optional input: FENCECRAFT_FIT_STEP=/path/to/file.step
pload ALL
set input hardware/collar/cad/collar-v1-full.step
if {[info exists env(FENCECRAFT_FIT_STEP)]} {set input $env(FENCECRAFT_FIT_STEP)}
stepread $input collar *
explode collar_1 So
set parts {}
foreach solid [directory collar_1_*] {
    regexp {Mass : *([0-9.e+\-]+)} [vprops $solid] -> volume
    set bounds [bounding $solid]
    puts [format "%-12s volume=%10.1f mm3  bounds=%s" $solid $volume $bounds]
    lassign $bounds x0 y0 z0 x1 y1 z1
    if {abs($x0+37.5)<0.01 && abs($y0+70.5)<0.01 && abs($z0)<0.01 && abs($z1-54)<0.01} {
        set housing $solid
        set housing_volume $volume
    }
    # The eight declared electronics envelopes lie entirely between the floor and lid.
    if {$z0>6.9 && $z1<52.1} {lappend parts $solid}
}
if {![info exists housing] || [llength $parts] != 8} {
    puts "FAIL: could not identify the housing and eight electronics envelopes"
    exit 1
}
if {abs($housing_volume-106910)>2} {
    puts "FAIL: base volume $housing_volume does not match the hollow R6 concept"
    exit 1
}
foreach part $parts {
    bcommon overlap $housing $part
    regexp {Mass : *([0-9.e+\-]+)} [vprops overlap] -> volume
    if {$volume>0.1} {
        puts "FAIL: housing intersects $part by $volume mm3"
        exit 1
    }
}
puts "PASS: hollow housing clears all eight declared electronics envelopes"
exit
