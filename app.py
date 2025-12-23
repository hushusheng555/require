import streamlit as st
import random
import pandas as pd
import datetime
import time

# ================= 配置与初始化 =================
st.set_page_config(page_title="Study 1 Simulation", layout="centered")

# 定义颜色常量
COL_BAD = "#FFCDD2"  # Error > 50 (Pink)
COL_GOOD = "#C8E6C9"  # Error < 40 (Green)
COL_NEU = "#FFFFFF"

# 强制黑色的样式 CSS
BLACK_TEXT_CSS = "color: #000000 !important; font-weight: bold;"

# 初始化 Session State (用于跨页面存储数据)
if 'init' not in st.session_state:
    st.session_state.init = True
    st.session_state.participant_id = f"Sub_{random.randint(10000, 99999)}"
    st.session_state.stage = 'consent'  # 当前流程阶段
    st.session_state.data_log = []  # 数据记录

    # 计数器
    st.session_state.cnt_history = 0
    st.session_state.cnt_extra_hist = 0
    st.session_state.cnt_personal = 0
    st.session_state.cnt_algo_pra = 0
    st.session_state.cnt_algo_extra = 0
    st.session_state.cnt_final = 0

    # 缓存数据
    st.session_state.history_records = []
    st.session_state.personal_records = []
    st.session_state.current_trial = None
    st.session_state.feedback_shown = False  # 控制是否显示反馈页
    st.session_state.user_last_input = 0  # 记录上次输入防止刷新丢失


# ================= 工具函数 =================

def log_data(stage, user_val, actual_val, algo_val=None):
    """记录数据到 Session State"""
    rec = {
        "id": st.session_state.participant_id,
        "time": datetime.datetime.now().isoformat(),
        "stage": stage,
        "user_forecast": user_val,
        "actual_demand": actual_val,
        "algo_forecast": algo_val,
        "abs_error": abs(user_val - actual_val)
    }
    st.session_state.data_log.append(rec)


def generate_trial():
    """生成符合论文参数的数据"""
    feat_a = random.randint(20, 80)
    feat_b = random.randint(-10, 10)
    err = random.gauss(0, 5)

    # True Demand
    true_y = int(round(131 + 1.6 * feat_a + 0.75 * feat_b + err))
    # Algo Prediction (Ignored B)
    algo_y = int(round(131 + 1.6 * feat_a))

    return {"A": feat_a, "B": feat_b, "True": true_y, "Algo": algo_y}


def get_error_style(err):
    """返回带颜色样式的CSS字符串，确保文字为黑色"""
    base_style = "color: black; font-weight: bold; padding: 10px; border-radius: 5px; text-align: center;"
    if err > 50:
        return f"background-color: {COL_BAD}; {base_style}"
    if err < 40:
        return f"background-color: {COL_GOOD}; {base_style}"
    return f"background-color: {COL_NEU}; border: 1px solid #ccc; {base_style}"


# ================= 页面渲染函数 =================

# --- 1. 知情同意与说明 ---
def render_consent():
    st.title("Experiment 1 Simulation")
    st.write("Welcome. Please read the instructions carefully.")
    st.info(f"Your Participant ID: {st.session_state.participant_id}")

    if st.button("I Agree"):
        st.session_state.stage = 'instructions'
        st.rerun()


def render_instructions():
    st.title("Instructions")
    st.markdown("""
    Imagine you are an analyst forecasting demand for new products.

    You have two features:
    * **Feature A (Public)**: Higher value -> Higher Demand
    * **Feature B (Private)**: Higher value -> Higher Demand

    Your goal is to **minimize prediction error**.
    """)
    if st.button("Next"):
        st.session_state.stage = 'compcheck_1'
        st.rerun()


# --- 2. 理解测试 (Checks) ---
def render_compcheck_1():
    st.subheader("Comprehension Check")
    st.write("Verify you understand:")
    st.markdown(
        "**True or false: Making a forecast that is too high is worse than making a forecast that is too low.**")

    ans = st.radio("Select Answer:", ["True", "False"], index=None)

    if st.button("Submit"):
        if ans == "False":
            st.session_state.stage = 'attent_check'
            st.rerun()
        else:
            st.error("Incorrect. The goal is to minimize absolute error (symmetric).")


def render_attent_check():
    st.subheader("Attention Check")
    st.markdown(
        "**What is a piece of information you will NOT have access to when making your demand forecasts during the Basic Forecasting Phase?**")

    opts = ["Feature A", "Feature B", "The Algorithm's Forecast", "None of the above"]
    ans = st.radio("Select Answer:", opts, index=None)

    if st.button("Submit"):
        if ans == "The Algorithm's Forecast":
            st.session_state.stage = 'demand_check_1'
            st.rerun()
        else:
            st.error("Incorrect. Correct answer: The Algorithm's Forecast.")


def render_demand_check_1():
    st.subheader("Concept Check 1")
    st.markdown("**Which product would you expect to have a larger demand?**")

    c1, c2 = st.columns(2)
    with c1:
        st.info("**Product 1**\n\nA=42, B=3")
    with c2:
        st.success("**Product 2**\n\nA=73, B=3")

    ans = st.radio("Your choice:", ["Product 1", "Product 2"], index=None)

    if st.button("Submit"):
        if ans == "Product 2":  # Higher A
            st.session_state.stage = 'demand_check_2'
            st.rerun()
        else:
            st.error("Incorrect. Higher Feature A = Higher Demand.")


def render_demand_check_2():
    st.subheader("Concept Check 2")
    st.markdown("**Which product would you expect to have a larger demand?**")

    c1, c2 = st.columns(2)
    with c1:
        st.success("**Product 1**\n\nA=23, B=6")
    with c2:
        st.info("**Product 2**\n\nA=23, B=-7")

    ans = st.radio("Your choice:", ["Product 1", "Product 2"], index=None)

    if st.button("Submit"):
        if ans == "Product 1":  # Higher B
            st.session_state.stage = 'history_phase'
            st.session_state.cnt_history = 0
            st.session_state.history_records = []
            st.rerun()
        else:
            st.error("Incorrect. Higher Feature B = Higher Demand.")


# --- 3. 历史阶段 (History Phase) ---
def render_history_phase():
    MAX_HIST = 20

    if st.session_state.cnt_history >= MAX_HIST:
        st.session_state.stage = 'ask_extra_history'
        st.rerun()
        return

    if st.session_state.current_trial is None:
        st.session_state.current_trial = generate_trial()
        st.session_state.history_records.append(st.session_state.current_trial)
        st.session_state.cnt_history += 1

    trial = st.session_state.current_trial

    st.subheader(f"History Phase ({st.session_state.cnt_history}/{MAX_HIST})")

    # 这里的样式做了修改，强制黑色字体
    st.markdown(f"""
    <div style="background-color:#FFFDE7; padding:20px; border-radius:10px; border:1px solid #FBC02D; color:black;">
        <h3 style="color:black; margin-top:0;">Item Data</h3>
        <p style="font-size:18px; color:black;"><b>Feature A:</b> {trial['A']}</p>
        <p style="font-size:18px; color:black;"><b>Feature B:</b> {trial['B']}</p>
        <hr style="border-color:#ccc;">
        <h2 style="color:#D32F2F; font-weight:bold;">ACTUAL DEMAND: {trial['True']}</h2>
    </div>
    """, unsafe_allow_html=True)

    if st.button("Next Item"):
        st.session_state.current_trial = None
        st.rerun()


def render_ask_extra_history():
    st.title("Mandatory History Complete")
    st.write("Do you want to view **EXTRA** history data?")

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Yes (View More)", type="primary"):
            st.session_state.stage = 'extra_history'
            st.session_state.cnt_extra_hist = 0
            st.rerun()
    with c2:
        if st.button("No (Go to Forecast)"):
            st.session_state.stage = 'history_summary'
            st.rerun()


def render_extra_history():
    MAX_EXTRA = 100

    if st.session_state.current_trial is None:
        st.session_state.current_trial = generate_trial()
        st.session_state.history_records.append(st.session_state.current_trial)
        st.session_state.cnt_extra_hist += 1

    trial = st.session_state.current_trial

    st.subheader(f"Extra History ({st.session_state.cnt_extra_hist}/{MAX_EXTRA})")

    st.markdown(f"""
    <div style="background-color:#FFFDE7; padding:20px; border-radius:10px; color:black;">
        <p style="font-size:18px; color:black;"><b>Feature A:</b> {trial['A']}</p>
        <p style="font-size:18px; color:black;"><b>Feature B:</b> {trial['B']}</p>
        <h3 style="color:#D32F2F; font-weight:bold;">ACTUAL DEMAND: {trial['True']}</h3>
    </div>
    """, unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        if st.session_state.cnt_extra_hist < MAX_EXTRA:
            if st.button("View Next Extra Item"):
                st.session_state.current_trial = None
                st.rerun()
    with c2:
        if st.button("Stop & Continue Experiment"):
            st.session_state.stage = 'history_summary'
            st.rerun()


def render_history_summary():
    st.title("History Data Summary")
    st.write(f"You viewed {len(st.session_state.history_records)} items.")

    df = pd.DataFrame(st.session_state.history_records)
    df.columns = ["Feat A", "Feat B", "Actual Demand", "Algo(Hidden)"]
    st.dataframe(df[["Feat A", "Feat B", "Actual Demand"]], use_container_width=True)

    if st.button("Start Forecasting Phase (No Algo)"):
        st.session_state.stage = 'personal_forecast'
        st.session_state.cnt_personal = 0
        st.session_state.current_trial = None
        st.rerun()


# --- 4. 无算法预测 (Personal Forecast) ---
def render_personal_forecast():
    MAX_PERSONAL = 20

    if st.session_state.cnt_personal >= MAX_PERSONAL and not st.session_state.feedback_shown:
        st.session_state.stage = 'attent_check_2'
        st.rerun()
        return

    if st.session_state.current_trial is None:
        st.session_state.current_trial = generate_trial()
        st.session_state.cnt_personal += 1
        st.session_state.feedback_shown = False

    trial = st.session_state.current_trial

    st.subheader(f"Basic Forecast ({st.session_state.cnt_personal}/{MAX_PERSONAL})")

    if not st.session_state.feedback_shown:
        # 使用HTML强制黑色字体
        st.markdown(f"""
        <div style="background-color:#E3F2FD; padding:20px; border-radius:10px; color:black;">
            <h4 style="color:black; margin:0;">Item Features</h4>
            <br>
            <p style="font-size:20px; color:black;"><b>Feature A:</b> {trial['A']}</p>
            <p style="font-size:20px; color:black;"><b>Feature B:</b> {trial['B']}</p>
        </div>
        """, unsafe_allow_html=True)

        with st.form("personal_form"):
            user_val = st.number_input("Your Forecast:", min_value=0, step=1)
            submitted = st.form_submit_button("Submit")

            if submitted:
                st.session_state.user_last_input = user_val
                st.session_state.feedback_shown = True

                err = abs(user_val - trial['True'])
                st.session_state.personal_records.append({
                    "Trial": trial, "User": user_val, "Err": err
                })
                log_data("personal", user_val, trial['True'])
                st.rerun()

    else:
        user_val = st.session_state.user_last_input
        actual = trial['True']
        err = abs(user_val - actual)

        st.write("### Result")
        c1, c2 = st.columns(2)
        c1.metric("Your Forecast", user_val)
        c2.metric("Actual Demand", actual)

        style = get_error_style(err)
        st.markdown(f'<div style="{style}">Absolute Error: {err}</div>', unsafe_allow_html=True)

        if st.button("Next Task"):
            st.session_state.current_trial = None
            st.session_state.feedback_shown = False
            st.rerun()


# --- 5. 算法引入 (Check 2 & Comparison) ---
def render_attent_check_2():
    st.subheader("Attention Check 2")
    st.markdown(
        "**During the Algorithmic Forecasting Phase, what additional piece of information will you have access to?**")

    opts = ["Feature A", "The Algorithm's Forecast", "Actual Demand"]
    ans = st.radio("Select Answer:", opts, index=None)

    if st.button("Submit"):
        if ans == "The Algorithm's Forecast":
            st.session_state.stage = 'algo_comparison'
            st.rerun()
        else:
            st.error("Incorrect. Correct answer: The Algorithm's Forecast.")


def render_algo_comparison():
    st.title("Performance Disclosure")
    st.write("Before using the algorithm, see how it would have performed on your previous items:")

    data = []
    for idx, rec in enumerate(st.session_state.personal_records):
        t = rec['Trial']
        algo_err = abs(t['Algo'] - t['True'])
        data.append({
            "Item": idx + 1,
            "A": t['A'],
            "B": t['B'],
            "Actual": t['True'],
            "You": rec['User'],
            "Your Err": rec['Err'],
            "Algo": t['Algo'],
            "Algo Err": algo_err
        })

    df = pd.DataFrame(data)
    st.dataframe(df, use_container_width=True)

    st.info("Compare 'Your Err' vs 'Algo Err' to understand the algorithm's performance.")

    if st.button("Start Algorithm Practice"):
        st.session_state.stage = 'algo_practice'
        st.session_state.cnt_algo_pra = 0
        st.session_state.current_trial = None
        st.rerun()


# --- 6. 算法练习 & 最终任务 (通用) ---
def render_algo_task_common(mode_name, max_count, next_stage_name, is_extra=False):
    counter_key = f"cnt_{mode_name}" if mode_name != 'final' else 'cnt_final'
    current_count = getattr(st.session_state, counter_key)

    if current_count >= max_count and not st.session_state.feedback_shown:
        if is_extra:
            st.session_state.stage = next_stage_name
            st.rerun()
        elif mode_name == 'algo_practice':
            st.session_state.stage = 'ask_extra_algo'
            st.rerun()
        else:
            st.session_state.stage = 'end'
            st.rerun()
        return

    if st.session_state.current_trial is None:
        st.session_state.current_trial = generate_trial()
        setattr(st.session_state, counter_key, current_count + 1)
        st.session_state.feedback_shown = False

    trial = st.session_state.current_trial
    display_count = getattr(st.session_state, counter_key)

    title_map = {
        'algo_practice': "Mandatory Practice",
        'algo_extra': "Extra Practice",
        'final': "Final Task"
    }
    st.subheader(f"{title_map.get(mode_name, 'Task')} ({display_count}/{max_count})")

    if not st.session_state.feedback_shown:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"""
            <div style="background-color:#E3F2FD; padding:15px; border-radius:10px; color:black;">
                <h5 style="color:black; margin:0;">Features</h5>
                <p style="color:black; font-size:16px;"><b>A:</b> {trial['A']}</p>
                <p style="color:black; font-size:16px;"><b>B:</b> {trial['B']}</p>
            </div>
            """, unsafe_allow_html=True)
        with c2:
            st.markdown(f"""
            <div style="background-color:#FFEBEE; padding:15px; border-radius:10px; color:black;">
                <h5 style="color:black; margin:0;">Algorithm</h5>
                <p style="color:#D32F2F; font-size:24px; font-weight:bold;">{trial['Algo']}</p>
            </div>
            """, unsafe_allow_html=True)

        with st.form("algo_form"):
            user_val = st.number_input("Your Final Forecast:", min_value=0, step=1)
            submitted = st.form_submit_button("Submit")

            if submitted:
                st.session_state.user_last_input = user_val
                st.session_state.feedback_shown = True
                log_data(mode_name, user_val, trial['True'], trial['Algo'])
                st.rerun()

    else:
        user_val = st.session_state.user_last_input
        actual = trial['True']
        algo_val = trial['Algo']

        user_err = abs(user_val - actual)
        algo_err = abs(algo_val - actual)

        st.write("### Result")
        st.markdown(f"<h3 style='color:black;'>Actual Demand: {actual}</h3>", unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            st.write("#### You")
            st.write(f"Forecast: {user_val}")
            style = get_error_style(user_err)
            st.markdown(f'<div style="{style}">Err: {user_err}</div>', unsafe_allow_html=True)

        with c2:
            st.write("#### Algorithm")
            st.write(f"Forecast: {algo_val}")
            style = get_error_style(algo_err)
            st.markdown(f'<div style="{style}">Err: {algo_err}</div>', unsafe_allow_html=True)

        st.write("---")

        if is_extra:
            c_next, c_exit = st.columns(2)
            with c_next:
                if st.button("Next Practice"):
                    st.session_state.current_trial = None
                    st.session_state.feedback_shown = False
                    st.rerun()
            with c_exit:
                if st.button("Exit to Final Task"):
                    st.session_state.stage = next_stage_name
                    st.session_state.cnt_final = 0
                    st.session_state.current_trial = None
                    st.session_state.feedback_shown = False
                    st.rerun()
        else:
            if st.button("Next"):
                st.session_state.current_trial = None
                st.session_state.feedback_shown = False
                st.rerun()


def render_ask_extra_algo():
    st.title("Mandatory Practice Complete")
    st.write("Do you want to do **EXTRA** practice with the algorithm?")

    c1, c2 = st.columns(2)
    with c1:
        if st.button("Yes (Practice More)"):
            st.session_state.stage = 'algo_extra'
            st.session_state.cnt_algo_extra = 0
            st.session_state.current_trial = None
            st.session_state.feedback_shown = False
            st.rerun()
    with c2:
        if st.button("No (Start Final Task)"):
            st.session_state.stage = 'final_task'
            st.session_state.cnt_final = 0
            st.session_state.current_trial = None
            st.session_state.feedback_shown = False
            st.rerun()


# --- 7. 结束页 ---
def render_end():
    st.title("Experiment Complete")
    st.success("Thank you for participating!")

    df = pd.DataFrame(st.session_state.data_log)
    if not df.empty:
        csv = df.to_csv(index=False).encode('utf-8')

        st.download_button(
            label="Download Experiment Data (CSV)",
            data=csv,
            file_name=f"data_{st.session_state.participant_id}.csv",
            mime="text/csv",
        )
    else:
        st.warning("No data recorded.")


# ================= 主路由逻辑 =================

STAGE_MAP = {
    'consent': render_consent,
    'instructions': render_instructions,
    'compcheck_1': render_compcheck_1,
    'attent_check': render_attent_check,
    'demand_check_1': render_demand_check_1,
    'demand_check_2': render_demand_check_2,
    'history_phase': render_history_phase,
    'ask_extra_history': render_ask_extra_history,
    'extra_history': render_extra_history,
    'history_summary': render_history_summary,
    'personal_forecast': render_personal_forecast,
    'attent_check_2': render_attent_check_2,
    'algo_comparison': render_algo_comparison,
    'algo_practice': lambda: render_algo_task_common('algo_practice', 20, 'ask_extra_algo', False),
    'ask_extra_algo': render_ask_extra_algo,
    'algo_extra': lambda: render_algo_task_common('algo_extra', 20, 'final_task', True),
    'final_task': lambda: render_algo_task_common('final', 20, 'end', False),
    'end': render_end
}

current_stage = st.session_state.stage
if current_stage in STAGE_MAP:
    STAGE_MAP[current_stage]()
else:
    st.error(f"Unknown stage: {current_stage}")