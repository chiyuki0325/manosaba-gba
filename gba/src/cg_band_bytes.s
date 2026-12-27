.section .rodata.cg_band_offsets,"a",%progbits
.balign 4
.global cg_band_offsets
cg_band_offsets:
.incbin "../assets/graphics/cg-bands.bin"

.balign 4
.global background_band_offsets
background_band_offsets:
.incbin "../assets/graphics/background-bands.bin"
