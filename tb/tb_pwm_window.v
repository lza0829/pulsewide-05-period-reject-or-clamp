`timescale 1ns/1ps
// 周期越窗波形巡检：合法对照、轻微越窗、严重越窗、越窗后改回合法再跑一圈。
// 期望值由外面按处置口径（禁出/夹住）算好后经 plusarg 传入，本台只做测与对拍。
module tb_pwm_window;
    reg clk = 0;
    reg rst_n = 0;
    reg enable = 0;
    reg load_pulse = 0;
    reg [7:0] period_cfg = 8'd16;
    reg [7:0] duty_cfg = 8'd6;
    always #5 clk = ~clk;

    wire pwm_p, pwm_n, wrap_out, sticky, a_seen, b_seen, batch_reject;
    wire [7:0] count_out, rise_count;
    wire [3:0] accepted_id;
    wire period_in_window, period_delivered, period_rejected;

    pwm_top dut (
        .clk(clk), .rst_n(rst_n), .enable(enable),
        .load_pulse(load_pulse), .period_cfg(period_cfg), .duty_cfg(duty_cfg), .dead_cfg(4'd0),
        .fault_pulse(1'b0), .clear_fault(1'b0),
        .pwm_p(pwm_p), .pwm_n(pwm_n), .count_out(count_out), .wrap_out(wrap_out),
        .rise_count(rise_count), .sticky(sticky), .a_seen(a_seen), .b_seen(b_seen),
        .accepted_id(accepted_id), .batch_reject(batch_reject),
        .period_in_window(period_in_window),
        .period_delivered(period_delivered),
        .period_rejected(period_rejected)
    );

    integer period0, duty0, rperiod, rduty;
    integer exp_first, exp_final;
    integer first_hi, first_lo, final_hi, final_lo;
    integer i;
    reg first_win, final_win, first_del, final_del;

    task measure(input integer cycles, output integer hi, output integer lo);
        integer k;
        begin
            hi = 0;
            lo = 0;
            for (k = 0; k < cycles; k = k + 1) begin
                @(posedge clk);
                if (pwm_p === 1'b1) hi = hi + 1;
                else if (pwm_p === 1'b0) lo = lo + 1;
            end
        end
    endtask

    initial begin
        if (!$value$plusargs("PERIOD=%d", period0)) period0 = 16;
        if (!$value$plusargs("DUTY=%d", duty0)) duty0 = 6;
        if (!$value$plusargs("RESTORE_PERIOD=%d", rperiod)) rperiod = 0;
        if (!$value$plusargs("RESTORE_DUTY=%d", rduty)) rduty = 6;
        if (!$value$plusargs("EXPECT_FIRST=%d", exp_first)) exp_first = -1;
        if (!$value$plusargs("EXPECT_FINAL=%d", exp_final)) exp_final = -1;

        period_cfg = period0[7:0];
        duty_cfg = duty0[7:0];
        #20 rst_n = 1;
        @(posedge clk);
        load_pulse = 1;
        @(posedge clk);
        load_pulse = 0;
        enable = 1;
        repeat (10) @(posedge clk);
        first_win = period_in_window;

        measure(64, first_hi, first_lo);
        first_del = (first_hi > 0) && (first_lo > 0);

        if (rperiod != 0) begin
            period_cfg = rperiod[7:0];
            duty_cfg = rduty[7:0];
            @(posedge clk);
            load_pulse = 1;
            @(posedge clk);
            load_pulse = 0;
            repeat (10) @(posedge clk);
            final_win = period_in_window;
            measure(64, final_hi, final_lo);
            final_del = (final_hi > 0) && (final_lo > 0);
        end else begin
            final_win = first_win;
            final_hi = first_hi;
            final_lo = first_lo;
            final_del = first_del;
        end

        $display("WINDOW_RESULT first_hi=%0d first_lo=%0d final_hi=%0d final_lo=%0d period_ok=%0b final_period_ok=%0b delivered=%0b rejected=%0b",
                 first_hi, first_lo, final_hi, final_lo, first_win, final_win,
                 period_delivered, period_rejected);

        if ((exp_first >= 0) && (exp_first != first_del)) begin
            $display("TB_FAIL window first expected=%0d got=%0d hi=%0d lo=%0d",
                     exp_first, first_del, first_hi, first_lo);
            $finish;
        end
        if ((exp_final >= 0) && (exp_final != final_del)) begin
            $display("TB_FAIL window final expected=%0d got=%0d hi=%0d lo=%0d",
                     exp_final, final_del, final_hi, final_lo);
            $finish;
        end
        $display("TB_PASS window first_hi=%0d final_hi=%0d", first_hi, final_hi);
        $finish;
    end
endmodule
