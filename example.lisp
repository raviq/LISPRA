;;; Example LISP code
(defun factorial (n)
  "Compute the factorial of N."
  (if (<= n 1)
      1
      (* n (factorial (- n 1)))))

(defun hello-world ()
  (format t "Hello, World!~%"))

;; Call the functions
(print (factorial 10))
(hello-world)

(let ((x 42)
      (name "LISP Editor"))
  (format t "~a: ~d~%" name x))
