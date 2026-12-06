# Experimental baseline: update digest and ICU deliberately after security review.
FROM public.ecr.aws/lambda/provided@sha256:21e332637522825aa8f59dbb5a357f99c5238d5ffeb1e2e0db1fe903e9d608f6
RUN dnf --releasever=2023.12.20261204 upgrade -y && \
    dnf --releasever=2023.12.20261204 install -y libicu-67.1-7.amzn2023.0.4 && \
    rpm -q libicu && dnf clean all
COPY . ${LAMBDA_TASK_ROOT}
RUN cp ${LAMBDA_TASK_ROOT}/Vyracare.Api.Proceedings ${LAMBDA_TASK_ROOT}/bootstrap && chmod 755 ${LAMBDA_TASK_ROOT}/bootstrap
CMD ["unused"]
