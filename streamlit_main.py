import os
import warnings
import numpy as np
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
from matplotlib import font_manager, rc
import platform
import seaborn as sns
import re
import streamlit as st

st.title("PyNps")

company_name = st.text_input(
    "회사명을 입력해 주세요",
    placeholder="검색할 회사명 입력"
)

class PensionData:
    # 생성자: 데이터파일 읽어온후 전처리 수행
    def __init__(self, filepath):
        warnings.simplefilter(action='ignore', category=pd.errors.DtypeWarning)

        # URL이면 os.path.join 쓰지 말고 filepath 그대로
        try:
            self.df = pd.read_csv(filepath, encoding="cp949")
        except UnicodeDecodeError:
            self.df = pd.read_csv(filepath, encoding="utf-8-sig")

        self.pattern1 = r'(\([^)]+\))'
        self.pattern2 = r'(\[[^)]+\])'
        self.pattern3 = r'[^A-Za-z0-9가-힣]'
        self.preprocess()

    def preprocess(self):
        mask = self.df['사업장업종코드'].replace({r'^\s+$': pd.NA}, regex=True).isna()
        self.df = self.df[~mask]
        self.df['사업장업종코드'] = self.df['사업장업종코드'].astype('int32')

        self.df.columns = [
            '자료생성년월', '사업장명', '사업자등록번호', '가입상태', '우편번호',
            '사업장지번상세주소', '주소', '고객법정동주소코드', '고객행정동주소코드',
            '시도코드', '시군구코드', '읍면동코드',
            '사업장형태구분코드 1 법인 2 개인', '업종코드', '업종코드명',
            '적용일자', '재등록일자', '탈퇴일자',
            '가입자수', '금액', '신규', '상실'
        ]

        df = self.df.drop(
            ['자료생성년월', '우편번호', '사업장지번상세주소', '고객법정동주소코드', '고객행정동주소코드',
             '사업장형태구분코드 1 법인 2 개인', '적용일자', '재등록일자'],
            axis=1
        )

        df['사업장명'] = df['사업장명'].apply(self.preprocessing)
        df['탈퇴일자_연도'] = pd.to_datetime(df['탈퇴일자']).dt.year
        df['탈퇴일자_월'] = pd.to_datetime(df['탈퇴일자']).dt.month
        df['시도'] = df['주소'].str.split(' ').str[0]

        df = df.loc[df['가입상태'] == 1].drop(['가입상태', '탈퇴일자'], axis=1).reset_index(drop=True)

        df['인당금액'] = df['금액'] / df['가입자수']
        df['월급여추정'] = df['인당금액'] / 9 * 100
        df['연간급여추정'] = df['월급여추정'] * 12

        self.df = df

    def preprocessing(self, x):
        x = re.sub(self.pattern1, '', x)
        x = re.sub(self.pattern2, '', x)
        x = re.sub(self.pattern3, ' ', x)
        x = re.sub(' +', ' ', x)
        return x

    def find_company(self, company_name):
        return self.df.loc[
            self.df['사업장명'].str.contains(company_name, na=False),
            ['사업장명', '월급여추정', '연간급여추정', '업종코드', '가입자수']
        ].sort_values('가입자수', ascending=False)

    def compare_company(self, company_name):
        company = self.find_company(company_name)
        if company.empty:
            return None

        code = company['업종코드'].iloc[0]
        df1 = self.df.loc[self.df['업종코드'] == code, ['월급여추정', '연간급여추정']].agg(['mean', 'count', 'min', 'max'])
        df1.columns = ['업종_월급여추정', '업종_연간급여추정']
        df1 = df1.T
        df1.columns = ['평균', '개수', '최소', '최대']
        df1.loc['업종_월급여추정', company_name] = company['월급여추정'].values[0]
        df1.loc['업종_연간급여추정', company_name] = company['연간급여추정'].values[0]
        return df1

    def get_data(self):
        return self.df


# 국민연금공단_국민연금 가입 사업장 내역_20251124.csv (Dropbox direct link)
file_path = "https://www.dropbox.com/scl/fi/q05nabk8r0822dy8q1kew/_-_20251124.csv?rlkey=x3z852i71fwm60kc69rijiwno&st=cxcnw7rz&dl=1"


@st.cache_resource
def read_pensiondata():
    return PensionData(file_path)


# --- Streamlit 실행부 ---
data = read_pensiondata()

if company_name:
    try:
        result = data.find_company(company_name)

        if result.empty:
            st.warning("해당 회사명을 포함하는 사업장이 없습니다.")
        else:
            st.subheader("검색 결과(가입자수 많은 순)")
            st.dataframe(result.head(50), use_container_width=True)

            st.subheader("동종 업종 비교")
            comp = data.compare_company(company_name)
            if comp is not None:
                st.dataframe(comp, use_container_width=True)

    except Exception as e:
        st.error(f"오류: {e}")
