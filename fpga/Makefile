# Radar C2 FPGA simulation Makefile (iverilog)
RTL_PKG   = rtl/pkg/radar_pkg.sv
TB_DIR    = rtl/tb
IVERILOG  = iverilog
VVP       = vvp
IVFLAGS   = -g2012 -I rtl/pkg -I rtl/signal -I rtl/dsp -I rtl/tracking -I rtl/comm -I rtl/top
RTL_SRCS  = $(wildcard rtl/signal/*.sv) $(wildcard rtl/dsp/*.sv) \
            $(wildcard rtl/tracking/*.sv) $(wildcard rtl/comm/*.sv) $(wildcard rtl/top/*.sv)

TB_TARGETS = pulse_generator_tb echo_simulator_tb matched_filter_tb \
             target_detector_tb cfar_detector_tb radar_top_tb

.PHONY: all clean $(TB_TARGETS)

all: $(TB_TARGETS)

sim/%.vvp: $(TB_DIR)/%.sv $(RTL_PKG) $(RTL_SRCS)
	@mkdir -p sim
	$(IVERILOG) $(IVFLAGS) -o $@ $(TB_DIR)/$*.sv $(RTL_SRCS) $(RTL_PKG)

$(TB_TARGETS): %: sim/%.vvp
	$(VVP) $<

clean:
	rm -rf sim/*.vvp
