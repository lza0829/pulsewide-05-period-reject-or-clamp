`include "pwm_params.vh"
// 周期越窗钩：把设定周期收进合法窗口，并按策略给出交付口径。
//   - 周期合法：原样透传，原有规矩不动。
//   - 周期越窗且夹住：周期夹到窗口边界，占空夹到 [1, 周期-1]，仍交一圈高低轮换。
//   - 周期越窗且禁出：周期改用默认值让计数器空转，交付灯熄灭，高拍被顶层闸掉。
module period_window #(
    parameter CLAMP = `PWM_PERIOD_CLAMP
) (
    input  wire [7:0] period_in,
    input  wire [7:0] duty_in,
    output wire [7:0] period_used,
    output wire [7:0] duty_used,
    output wire       in_window,
    output wire       delivered,
    output wire       rejected
);
    wire [7:0] clamped_period = (period_in < `PWM_PERIOD_MIN) ? `PWM_PERIOD_MIN : `PWM_PERIOD_MAX;
    wire [7:0] duty_ceiling = (clamped_period == 8'd0) ? 8'd1 : (clamped_period - 8'd1);
    wire [7:0] clamped_duty =
        (duty_in == 8'd0)        ? 8'd1 :
        (duty_in > duty_ceiling) ? duty_ceiling :
                                   duty_in;

    assign in_window = (period_in >= `PWM_PERIOD_MIN) && (period_in <= `PWM_PERIOD_MAX);

    assign period_used = in_window ? period_in : (CLAMP ? clamped_period : `PWM_PERIOD);
    assign duty_used   = in_window ? duty_in   : (CLAMP ? clamped_duty   : duty_in);

    assign delivered = in_window || (CLAMP != 0);
    assign rejected  = !in_window && (CLAMP == 0);
endmodule
