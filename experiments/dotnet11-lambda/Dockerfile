FROM public.ecr.aws/lambda/provided:al2023
RUN dnf install -y libicu && dnf clean all
COPY . ${LAMBDA_TASK_ROOT}
RUN cp ${LAMBDA_TASK_ROOT}/Vyracare.Api.Proceedings ${LAMBDA_TASK_ROOT}/bootstrap && chmod 755 ${LAMBDA_TASK_ROOT}/bootstrap
CMD ["unused"]
