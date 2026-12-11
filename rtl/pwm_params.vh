`ifndef PWM_PARAMS_VH
`define PWM_PARAMS_VH
`define PWM_CLK_DIV  4
`define PWM_PERIOD   16
`define PWM_DUTY     6
`define PWM_DEAD     2

// 周期合法窗口：周期长度必须落在 [MIN, MAX] 才允许正常交圈。
`ifndef PWM_PERIOD_MIN
`define PWM_PERIOD_MIN 2
`endif
`ifndef PWM_PERIOD_MAX
`define PWM_PERIOD_MAX 64
`endif

// 周期越窗处置口径：
//   1 = 夹住仍交圈（边界收束后照常交付一圈高低轮换）
//   0 = 禁出成品（越窗后不交付可作成品的高拍集合）
`ifndef PWM_PERIOD_CLAMP
`define PWM_PERIOD_CLAMP 0
`endif
`endif
