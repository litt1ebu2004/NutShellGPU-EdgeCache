# Run from OpenROAD's src/drt/test directory.
set output $::env(CACHE_TEST_OUTPUT)
file mkdir $output
read_lef Nangate45/Nangate45_tech.lef
read_lef Nangate45/Nangate45_stdcell.lef
read_def gcd_nangate45_preroute.def
read_guides gcd_nangate45.route_guide
set_thread_count 2
detailed_route -output_drc $output/drc.rpt -verbose 1
write_def $output/route.def
puts "CACHE_SMOKE_COMPLETE"
