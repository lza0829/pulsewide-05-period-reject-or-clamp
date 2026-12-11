`include "pwm_params.vh"
// 合装顶层：周期 + 占空 + 死区 + 边沿 + 四只空钩
module pwm_top #(
    parameter CLAMP = `PWM_PERIOD_CLAMP
) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       enable,
    input  wire       load_pulse,
    input  wire [7:0] period_cfg,
    input  wire [7:0] duty_cfg,
    input  wire [3:0] dead_cfg,
    input  wire       fault_pulse,
    input  wire       clear_fault,
    output wire       pwm_p,
    output wire       pwm_n,
    output wire [7:0] count_out,
    output wire       wrap_out,
    output wire [7:0] rise_count,
    output wire       sticky,
    output wire       a_seen,
    output wire       b_seen,
    output wire [3:0] accepted_id,
    output wire       batch_reject,
    output wire       period_in_window,
    output wire       period_delivered,
    output wire       period_rejected
);
    wire [7:0] period_live;
    wire [7:0] duty_live;
    wire [7:0] period_win;
    wire [7:0] duty_win;
    wire       period_ok;
    wire       delivered;
    wire       rejected;
    wire [7:0] count;
    wire       wrap;
    wire       raw_high;
    wire       gated_high;
    wire       counter_enable;
    wire       out_high;
    wire       out_low;

    mid_reload u_mid (
        .clk(clk), .rst_n(rst_n), .load_pulse(load_pulse),
        .period_in(period_cfg), .duty_in(duty_cfg),
        .period_live(period_live), .duty_live(duty_live)
    );

    // 周期越窗钩：合法周期原样透传；越窗按口径收束或禁出。
    period_window #(.CLAMP(CLAMP)) u_window (
        .period_in(period_live), .duty_in(duty_live),
        .period_used(period_win), .duty_used(duty_win),
        .in_window(period_ok), .delivered(delivered), .rejected(rejected)
    );

    period_counter u_cnt (
        .clk(clk), .rst_n(rst_n), .enable(counter_enable),
        .period(period_win), .count(count), .wrap(wrap)
    );

    duty_compare u_duty (
        .count(count), .duty(duty_win), .high(raw_high)
    );

    // 禁出时闸掉高拍集合：占空对照上不出现可作成品的高电平。
    assign gated_high = raw_high & delivered;

    // 越窗禁出时停在原地，不空转计数器；合法周期或夹住口径照常走圈。
    assign counter_enable = enable & delivered;

    deadtime_insert u_dead (
        .clk(clk), .rst_n(rst_n), .raw_high(gated_high),
        .dead(dead_cfg), .out_high(out_high), .out_low(out_low)
    );

    pwm_shaper u_shape (
        .hi(out_high), .lo(out_low), .pwm_p(pwm_p), .pwm_n(pwm_n)
    );

    edge_stamp u_edge (
        .clk(clk), .rst_n(rst_n), .sample(pwm_p), .rise_count(rise_count)
    );

    fault_sticky u_fault (
        .clk(clk), .rst_n(rst_n), .fault_pulse(fault_pulse),
        .clear(clear_fault), .sticky(sticky)
    );

    dual_channel u_dual (
        .clk(clk), .rst_n(rst_n), .a_high(pwm_p), .b_high(pwm_n),
        .a_seen(a_seen), .b_seen(b_seen)
    );

    batch_pack u_batch (
        .clk(clk), .rst_n(rst_n), .pack_id(4'd1), .pack_bad(1'b0),
        .accepted_id(accepted_id), .reject(batch_reject)
    );

    assign count_out = count;
    assign wrap_out = wrap;
    assign period_in_window = period_ok;
    assign period_delivered = delivered;
    assign period_rejected = rejected;
endmodule
