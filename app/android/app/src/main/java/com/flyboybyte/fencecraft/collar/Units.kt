package com.flyboybyte.fencecraft.collar

// Shown in feet, as the ranch app; stored, logged and given to the firmware in metres.
const val FT_PER_M = 3.28084
fun ft(m: Double) = "%.0f ft".format(m * FT_PER_M)
